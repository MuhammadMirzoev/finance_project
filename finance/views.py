"""
Views for finance API
"""
from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.authtoken.models import Token
from django.contrib.auth.models import User
from django.db.models import Q, Sum, Count
from django.utils import timezone
from datetime import datetime, timedelta
from django_filters.rest_framework import DjangoFilterBackend
from .models import (
    Account, Category, Merchant, Tag, Transaction, Transfer,
    Budget, Goal, ImportBatch, CategorizationRule, NotificationSetting
)
from .serializers import (
    UserSerializer, UserRegistrationSerializer, AccountSerializer, CategorySerializer,
    MerchantSerializer, TagSerializer, TransactionSerializer, TransferSerializer,
    BudgetSerializer, GoalSerializer, ImportBatchSerializer, CategorizationRuleSerializer,
    NotificationSettingSerializer
)
from .tasks import process_csv_import_task, apply_categorization_rules_task


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def me(self, request):
        serializer = self.get_serializer(request.user)
        return Response(serializer.data)

    @action(detail=False, methods=['post'], permission_classes=[AllowAny])
    def register(self, request):
        serializer = UserRegistrationSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            # Делаем пользователя staff для доступа к админке
            user.is_staff = True
            user.save()
            token, created = Token.objects.get_or_create(user=user)
            return Response({
                'user': UserSerializer(user).data,
                'token': token.key,
                'admin_url': f'/admin/login/?token={token.key}'
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['get', 'post'], permission_classes=[IsAuthenticated])
    def get_token(self, request):
        """Получить или создать токен для текущего пользователя"""
        token, created = Token.objects.get_or_create(user=request.user)
        # Делаем пользователя staff если его ещё нет
        if not request.user.is_staff:
            request.user.is_staff = True
            request.user.save()
        return Response({
            'token': token.key,
            'created': created,
            'admin_url': f'/admin/login/?token={token.key}'
        })


class AccountViewSet(viewsets.ModelViewSet):
    serializer_class = AccountSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['currency', 'type', 'is_archived']
    search_fields = ['name']
    ordering_fields = ['created_at', 'name']
    ordering = ['-created_at']

    def get_queryset(self):
        return Account.objects.filter(user=self.request.user)


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['kind', 'parent', 'is_system']
    search_fields = ['name']

    def get_queryset(self):
        return Category.objects.filter(
            Q(user=self.request.user) | Q(is_system=True)
        )


class MerchantViewSet(viewsets.ModelViewSet):
    serializer_class = MerchantSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'aliases']
    ordering_fields = ['name', 'created_at']
    ordering = ['name']

    def get_queryset(self):
        return Merchant.objects.filter(user=self.request.user)


class TagViewSet(viewsets.ModelViewSet):
    serializer_class = TagSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name']
    ordering_fields = ['name']
    ordering = ['name']

    def get_queryset(self):
        return Tag.objects.filter(user=self.request.user)


class TransactionViewSet(viewsets.ModelViewSet):
    serializer_class = TransactionSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['account', 'type', 'status', 'category', 'merchant', 'currency']
    search_fields = ['description', 'external_id']
    ordering_fields = ['occurred_at', 'amount', 'created_at']
    ordering = ['-occurred_at']

    def get_queryset(self):
        queryset = Transaction.objects.filter(user=self.request.user)
        
        # Фильтр по дате
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')
        if date_from:
            queryset = queryset.filter(occurred_at__gte=date_from)
        if date_to:
            queryset = queryset.filter(occurred_at__lte=date_to)
        
        # Фильтр по сумме
        amount_min = self.request.query_params.get('amount_min')
        amount_max = self.request.query_params.get('amount_max')
        if amount_min:
            queryset = queryset.filter(amount__gte=amount_min)
        if amount_max:
            queryset = queryset.filter(amount__lte=amount_max)
        
        # Фильтр по тегам
        tags = self.request.query_params.get('tags')
        if tags:
            tag_ids = tags.split(',')
            queryset = queryset.filter(tags__id__in=tag_ids).distinct()
        
        return queryset.select_related('account', 'category', 'merchant').prefetch_related('tags')

    def perform_create(self, serializer):
        transaction = serializer.save(user=self.request.user)
        if not transaction.import_hash:
            transaction.import_hash = transaction.generate_import_hash()
            transaction.save()

    @action(detail=False, methods=['post'])
    def recategorize(self, request):
        """Переклассификация транзакций по правилам"""
        date_from = request.data.get('date_from')
        date_to = request.data.get('date_to')
        transaction_ids = request.data.get('transaction_ids', [])
        
        queryset = Transaction.objects.filter(user=request.user, status='confirmed')
        
        if date_from:
            queryset = queryset.filter(occurred_at__gte=date_from)
        if date_to:
            queryset = queryset.filter(occurred_at__lte=date_to)
        if transaction_ids:
            queryset = queryset.filter(id__in=transaction_ids)
        
        preview = request.data.get('preview', False)
        updated_count = 0
        changes = []
        
        for transaction in queryset:
            rules = CategorizationRule.objects.filter(
                user=request.user,
                is_active=True
            ).order_by('-priority')
            
            for rule in rules:
                if rule.matches(transaction):
                    if preview:
                        changes.append({
                            'transaction_id': transaction.id,
                            'description': transaction.description,
                            'current_category': transaction.category.name if transaction.category else None,
                            'new_category': rule.set_category.name if rule.set_category else None,
                            'rule': str(rule)
                        })
                    else:
                        rule.apply(transaction)
                    updated_count += 1
                    break
        
        return Response({
            'updated_count': updated_count,
            'preview': preview,
            'changes': changes if preview else None
        })


class TransferViewSet(viewsets.ModelViewSet):
    serializer_class = TransferSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    ordering_fields = ['occurred_at', 'created_at']
    ordering = ['-occurred_at']

    def get_queryset(self):
        return Transfer.objects.filter(user=self.request.user).select_related('from_account', 'to_account')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class BudgetViewSet(viewsets.ModelViewSet):
    serializer_class = BudgetSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['period', 'category']
    ordering_fields = ['period_start', 'created_at']
    ordering = ['-period_start']

    def get_queryset(self):
        return Budget.objects.filter(user=self.request.user).select_related('category')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class GoalViewSet(viewsets.ModelViewSet):
    serializer_class = GoalSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['status', 'linked_account']
    ordering_fields = ['target_date', 'created_at']
    ordering = ['target_date']

    def get_queryset(self):
        return Goal.objects.filter(user=self.request.user).select_related('linked_account', 'tag')

    def perform_create(self, serializer):
        goal = serializer.save(user=self.request.user)
        goal.update_progress()

    @action(detail=True, methods=['post'])
    def update_progress(self, request, pk=None):
        goal = self.get_object()
        goal.update_progress()
        return Response(GoalSerializer(goal).data)


class ImportBatchViewSet(viewsets.ModelViewSet):
    serializer_class = ImportBatchSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['status', 'source', 'account']
    ordering_fields = ['started_at', 'finished_at']
    ordering = ['-started_at']

    def get_queryset(self):
        return ImportBatch.objects.filter(user=self.request.user).select_related('account')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=False, methods=['post'])
    def upload_csv(self, request):
        """Загрузка CSV файла для импорта"""
        account_id = request.data.get('account_id')
        csv_file = request.FILES.get('file')
        column_mapping = request.data.get('column_mapping', {})
        
        if not account_id or not csv_file:
            return Response(
                {'error': 'account_id and file are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            account = Account.objects.get(id=account_id, user=request.user)
        except Account.DoesNotExist:
            return Response(
                {'error': 'Account not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Чтение CSV файла
        csv_data = csv_file.read().decode('utf-8')
        
        # Создание батча
        batch = ImportBatch.objects.create(
            user=request.user,
            account=account,
            source='csv',
            filename=csv_file.name,
            status='pending',
            metadata={
                'csv_data': csv_data,
                'column_mapping': column_mapping
            }
        )
        
        # Запуск задачи обработки (синхронно или асинхронно в зависимости от настроек)
        try:
            process_csv_import_task.delay(batch.id)
        except Exception:
            # Если Celery не настроен, выполняем синхронно
            process_csv_import_task(batch.id)
        
        return Response(ImportBatchSerializer(batch).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def retry(self, request, pk=None):
        """Повторная обработка батча"""
        batch = self.get_object()
        if batch.status == 'failed':
            batch.status = 'pending'
            batch.save()
            process_csv_import_task.delay(batch.id)
            return Response({'status': 'retry_started'})
        return Response({'error': 'Batch is not in failed state'}, status=status.HTTP_400_BAD_REQUEST)


class CategorizationRuleViewSet(viewsets.ModelViewSet):
    serializer_class = CategorizationRuleSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['is_active', 'condition']
    ordering_fields = ['priority', 'created_at']
    ordering = ['-priority', 'created_at']

    def get_queryset(self):
        return CategorizationRule.objects.filter(user=self.request.user).prefetch_related('set_tags')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class NotificationSettingViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSettingSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['channel', 'enabled']

    def get_queryset(self):
        return NotificationSetting.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class DashboardViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get'])
    def summary(self, request):
        """Общая статистика за период"""
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        
        if not date_from:
            date_from = (timezone.now() - timedelta(days=30)).date()
        else:
            date_from = datetime.fromisoformat(date_from).date()
        
        if not date_to:
            date_to = timezone.now().date()
        else:
            date_to = datetime.fromisoformat(date_to).date()
        
        transactions = Transaction.objects.filter(
            user=request.user,
            status='confirmed',
            occurred_at__date__gte=date_from,
            occurred_at__date__lte=date_to
        )
        
        income = transactions.filter(type='income').aggregate(total=Sum('amount'))['total'] or 0
        expense = abs(transactions.filter(type='expense').aggregate(total=Sum('amount'))['total'] or 0)
        balance = income - expense
        
        # Топ категорий расходов
        top_categories = transactions.filter(type='expense').values(
            'category__name'
        ).annotate(
            total=Sum('amount')
        ).order_by('-total')[:10]
        
        # Топ мерчантов
        top_merchants = transactions.filter(type='expense').values(
            'merchant__name'
        ).annotate(
            total=Sum('amount')
        ).order_by('-total')[:10]
        
        return Response({
            'period': {
                'from': date_from,
                'to': date_to
            },
            'summary': {
                'income': float(income),
                'expense': float(expense),
                'balance': float(balance)
            },
            'top_categories': list(top_categories),
            'top_merchants': list(top_merchants)
        })

    @action(detail=False, methods=['get'])
    def breakdown(self, request):
        """Разбивка расходов по категориям"""
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        
        if not date_from:
            date_from = (timezone.now() - timedelta(days=30)).date()
        else:
            date_from = datetime.fromisoformat(date_from).date()
        
        if not date_to:
            date_to = timezone.now().date()
        else:
            date_to = datetime.fromisoformat(date_to).date()
        
        breakdown = Transaction.objects.filter(
            user=request.user,
            type='expense',
            status='confirmed',
            occurred_at__date__gte=date_from,
            occurred_at__date__lte=date_to
        ).values(
            'category__name', 'category__id'
        ).annotate(
            total=Sum('amount'),
            count=Count('id')
        ).order_by('-total')
        
        return Response({
            'period': {
                'from': date_from,
                'to': date_to
            },
            'breakdown': list(breakdown)
        })

