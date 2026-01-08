"""
Models for Personal Finance & Budgeting application
"""
import hashlib
import json
from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.utils import timezone


class TimestampedModel(models.Model):
    """Abstract model with created_at and updated_at timestamps"""
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Account(TimestampedModel):
    """Счёт/кошелёк пользователя"""
    CURRENCY_CHOICES = [
        ('RUB', 'RUB'),
        ('USD', 'USD'),
        ('EUR', 'EUR'),
        ('GBP', 'GBP'),
    ]
    
    TYPE_CHOICES = [
        ('cash', 'Наличные'),
        ('bank', 'Банковский счёт'),
        ('card', 'Банковская карта'),
        ('investment', 'Инвестиционный счёт'),
        ('other', 'Другое'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='accounts')
    name = models.CharField(max_length=200)
    currency = models.CharField(max_length=3, choices=CURRENCY_CHOICES, default='RUB')
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='bank')
    initial_balance = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    is_archived = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'is_archived']),
        ]

    def __str__(self):
        return f"{self.name} ({self.currency})"

    @property
    def current_balance(self):
        """Текущий баланс счёта"""
        confirmed_transactions = self.transactions.filter(
            status='confirmed'
        ).aggregate(
            income=models.Sum('amount', filter=models.Q(type='income')),
            expense=models.Sum('amount', filter=models.Q(type='expense')),
            transfer_in=models.Sum('amount', filter=models.Q(type='transfer', amount__gt=0)),
            transfer_out=models.Sum('amount', filter=models.Q(type='transfer', amount__lt=0)),
        )
        
        income = confirmed_transactions['income'] or Decimal('0')
        expense = abs(confirmed_transactions['expense'] or Decimal('0'))
        transfer_in = confirmed_transactions['transfer_in'] or Decimal('0')
        transfer_out = abs(confirmed_transactions['transfer_out'] or Decimal('0'))
        
        return self.initial_balance + income - expense + transfer_in - transfer_out


class Category(TimestampedModel):
    """Категория доходов/расходов"""
    KIND_CHOICES = [
        ('income', 'Доход'),
        ('expense', 'Расход'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='categories', null=True, blank=True)
    name = models.CharField(max_length=200)
    kind = models.CharField(max_length=10, choices=KIND_CHOICES)
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='children')
    icon = models.CharField(max_length=50, blank=True)
    color = models.CharField(max_length=7, blank=True)  # HEX color
    is_system = models.BooleanField(default=False)  # Системные категории по умолчанию

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['kind', 'name']
        indexes = [
            models.Index(fields=['user', 'kind']),
        ]

    def __str__(self):
        return self.name


class Merchant(TimestampedModel):
    """Контрагент (магазин, получатель платежа и т.д.)"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='merchants')
    name = models.CharField(max_length=200)
    aliases = models.JSONField(default=list, blank=True)  # Альтернативные названия

    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['user', 'name']),
        ]

    def __str__(self):
        return self.name


class Tag(TimestampedModel):
    """Тег для транзакций"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='tags')
    name = models.CharField(max_length=100)

    class Meta:
        unique_together = [['user', 'name']]
        ordering = ['name']

    def __str__(self):
        return self.name


class Transaction(TimestampedModel):
    """Транзакция (доход/расход/перевод)"""
    TYPE_CHOICES = [
        ('income', 'Доход'),
        ('expense', 'Расход'),
        ('transfer', 'Перевод'),
    ]

    STATUS_CHOICES = [
        ('pending', 'Ожидает подтверждения'),
        ('confirmed', 'Подтверждена'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transactions')
    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name='transactions')
    amount = models.DecimalField(max_digits=15, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    currency = models.CharField(max_length=3, default='RUB')
    type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    occurred_at = models.DateTimeField(default=timezone.now)
    description = models.TextField(blank=True)
    merchant = models.ForeignKey(Merchant, on_delete=models.SET_NULL, null=True, blank=True, related_name='transactions')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='transactions')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='confirmed')
    external_id = models.CharField(max_length=200, blank=True, db_index=True)
    import_hash = models.CharField(max_length=64, blank=True, db_index=True)
    metadata = models.JSONField(default=dict, blank=True)
    tags = models.ManyToManyField(Tag, blank=True, related_name='transactions')
    linked_transfer = models.ForeignKey('Transfer', on_delete=models.SET_NULL, null=True, blank=True, related_name='transactions')

    class Meta:
        ordering = ['-occurred_at']
        indexes = [
            models.Index(fields=['user', 'occurred_at']),
            models.Index(fields=['account', 'occurred_at']),
            models.Index(fields=['category', 'occurred_at']),
            models.Index(fields=['merchant', 'occurred_at']),
            models.Index(fields=['import_hash']),
            models.Index(fields=['external_id']),
        ]

    def __str__(self):
        return f"{self.type} {self.amount} {self.currency} - {self.description[:50]}"

    def save(self, *args, **kwargs):
        if not self.currency:
            self.currency = self.account.currency
        super().save(*args, **kwargs)

    def generate_import_hash(self):
        """Генерация хеша для дедупликации"""
        hash_string = f"{self.occurred_at.isoformat()}{self.amount}{self.description}{self.external_id}{self.account_id}"
        return hashlib.sha256(hash_string.encode()).hexdigest()


class Transfer(TimestampedModel):
    """Перевод между счетами"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transfers')
    from_account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name='outgoing_transfers')
    to_account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name='incoming_transfers')
    amount_from = models.DecimalField(max_digits=15, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    amount_to = models.DecimalField(max_digits=15, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    occurred_at = models.DateTimeField(default=timezone.now)
    fee = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['-occurred_at']
        indexes = [
            models.Index(fields=['user', 'occurred_at']),
        ]

    def __str__(self):
        return f"{self.amount_from} {self.from_account.currency} -> {self.amount_to} {self.to_account.currency}"

    def create_transactions(self):
        """Создание связанных транзакций для перевода"""
        from_account_transaction = Transaction.objects.create(
            user=self.user,
            account=self.from_account,
            amount=-self.amount_from,
            currency=self.from_account.currency,
            type='transfer',
            occurred_at=self.occurred_at,
            description=self.description or f"Перевод на {self.to_account.name}",
            linked_transfer=self,
        )
        
        to_account_transaction = Transaction.objects.create(
            user=self.user,
            account=self.to_account,
            amount=self.amount_to,
            currency=self.to_account.currency,
            type='transfer',
            occurred_at=self.occurred_at,
            description=self.description or f"Перевод с {self.from_account.name}",
            linked_transfer=self,
        )
        
        return from_account_transaction, to_account_transaction


class Budget(TimestampedModel):
    """Бюджет на период"""
    PERIOD_CHOICES = [
        ('month', 'Месяц'),
        ('year', 'Год'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='budgets')
    period = models.CharField(max_length=10, choices=PERIOD_CHOICES, default='month')
    period_start = models.DateField()  # Начало периода (например, 2024-01-01)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, null=True, blank=True, related_name='budgets')
    limit_amount = models.DecimalField(max_digits=15, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    rollover = models.BooleanField(default=False)  # Перенос остатка на следующий период

    class Meta:
        unique_together = [['user', 'period', 'period_start', 'category']]
        ordering = ['-period_start']
        indexes = [
            models.Index(fields=['user', 'period_start']),
        ]

    def __str__(self):
        category_name = self.category.name if self.category else "Общий"
        return f"{category_name} - {self.limit_amount} за {self.period_start}"

    @property
    def spent_amount(self):
        """Потраченная сумма за период"""
        from django.db.models import Q, Sum
        from datetime import datetime, timedelta
        
        period_end = self.period_start
        if self.period == 'month':
            # Следующий месяц
            if period_end.month == 12:
                period_end = period_end.replace(year=period_end.year + 1, month=1)
            else:
                period_end = period_end.replace(month=period_end.month + 1)
        
        qs = Transaction.objects.filter(
            user=self.user,
            type='expense',
            status='confirmed',
            occurred_at__gte=datetime.combine(self.period_start, datetime.min.time()),
            occurred_at__lt=datetime.combine(period_end, datetime.min.time()),
        )
        
        if self.category:
            qs = qs.filter(category=self.category)
        
        result = qs.aggregate(total=Sum('amount'))
        return abs(result['total'] or Decimal('0'))

    @property
    def remaining_amount(self):
        """Остаток бюджета"""
        return self.limit_amount - self.spent_amount

    @property
    def is_exceeded(self):
        """Превышен ли бюджет"""
        return self.spent_amount > self.limit_amount


class Goal(TimestampedModel):
    """Цель накопления"""
    STATUS_CHOICES = [
        ('on_track', 'В плане'),
        ('risk', 'Под угрозой'),
        ('achieved', 'Достигнута'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='goals')
    name = models.CharField(max_length=200)
    target_amount = models.DecimalField(max_digits=15, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    target_date = models.DateField()
    linked_account = models.ForeignKey(Account, on_delete=models.CASCADE, null=True, blank=True, related_name='goals')
    current_progress = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    tag = models.ForeignKey(Tag, on_delete=models.SET_NULL, null=True, blank=True, related_name='goals')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='on_track')

    class Meta:
        ordering = ['target_date']
        indexes = [
            models.Index(fields=['user', 'target_date']),
        ]

    def __str__(self):
        return f"{self.name} - {self.current_progress}/{self.target_amount}"

    def update_progress(self):
        """Обновление прогресса цели"""
        if self.linked_account:
            # Автоматический расчёт по балансу счёта
            self.current_progress = self.linked_account.current_balance
        elif self.tag:
            # Расчёт по транзакциям с тегом
            from django.db.models import Sum
            result = Transaction.objects.filter(
                user=self.user,
                tags=self.tag,
                type='income',
                status='confirmed'
            ).aggregate(total=Sum('amount'))
            self.current_progress = result['total'] or Decimal('0')
        
        self.save()
        self.update_status()

    def update_status(self):
        """Обновление статуса цели"""
        progress_percent = (self.current_progress / self.target_amount) * 100
        days_remaining = (self.target_date - timezone.now().date()).days
        
        if self.current_progress >= self.target_amount:
            self.status = 'achieved'
        elif days_remaining > 0:
            # Простая логика: если прогресс меньше ожидаемого процента
            expected_progress = (1 - days_remaining / 365) * self.target_amount if days_remaining < 365 else self.target_amount * 0.5
            if self.current_progress < expected_progress * 0.7:
                self.status = 'risk'
            else:
                self.status = 'on_track'
        else:
            self.status = 'risk' if self.current_progress < self.target_amount else 'achieved'
        
        self.save(update_fields=['status'])


class ImportBatch(TimestampedModel):
    """Пакет импорта выписки"""
    STATUS_CHOICES = [
        ('pending', 'Ожидает обработки'),
        ('processing', 'Обрабатывается'),
        ('completed', 'Завершён'),
        ('failed', 'Ошибка'),
    ]

    SOURCE_CHOICES = [
        ('csv', 'CSV файл'),
        ('manual', 'Ручной ввод'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='import_batches')
    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name='import_batches')
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default='csv')
    filename = models.CharField(max_length=255, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    stats = models.JSONField(default=dict)  # {new: 10, duplicates: 5, errors: 2}
    errors = models.JSONField(default=list)  # [{row: 5, error: "..."}]

    class Meta:
        ordering = ['-started_at']
        indexes = [
            models.Index(fields=['user', 'status']),
        ]

    def __str__(self):
        return f"Импорт {self.filename} - {self.status}"


class CategorizationRule(TimestampedModel):
    """Правило автокатегоризации"""
    CONDITION_CHOICES = [
        ('contains', 'Содержит текст'),
        ('regex', 'Регулярное выражение'),
        ('merchant', 'Контрагент'),
        ('amount_range', 'Диапазон суммы'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='categorization_rules')
    priority = models.IntegerField(default=0)  # Чем выше, тем приоритетнее
    condition = models.CharField(max_length=20, choices=CONDITION_CHOICES)
    pattern = models.CharField(max_length=500)  # Паттерн для поиска
    set_category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='rules')
    set_merchant = models.ForeignKey(Merchant, on_delete=models.SET_NULL, null=True, blank=True, related_name='rules')
    set_tags = models.ManyToManyField(Tag, blank=True, related_name='rules')
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-priority', 'created_at']
        indexes = [
            models.Index(fields=['user', 'is_active']),
        ]

    def __str__(self):
        return f"{self.condition}: {self.pattern} -> {self.set_category}"

    def matches(self, transaction):
        """Проверка соответствия транзакции правилу"""
        import re
        from decimal import Decimal
        
        if self.condition == 'contains':
            return self.pattern.lower() in transaction.description.lower()
        
        elif self.condition == 'regex':
            try:
                return bool(re.search(self.pattern, transaction.description, re.IGNORECASE))
            except re.error:
                return False
        
        elif self.condition == 'merchant':
            if transaction.merchant:
                merchant_names = [transaction.merchant.name.lower()]
                if transaction.merchant.aliases:
                    merchant_names.extend([alias.lower() for alias in transaction.merchant.aliases])
                return self.pattern.lower() in merchant_names
            return False
        
        elif self.condition == 'amount_range':
            try:
                parts = self.pattern.split('-')
                if len(parts) == 2:
                    min_amount = Decimal(parts[0].strip())
                    max_amount = Decimal(parts[1].strip())
                    return min_amount <= abs(transaction.amount) <= max_amount
            except (ValueError, IndexError):
                pass
            return False
        
        return False

    def apply(self, transaction):
        """Применение правила к транзакции"""
        if self.set_category:
            transaction.category = self.set_category
        
        if self.set_merchant:
            transaction.merchant = self.set_merchant
        
        if self.set_tags.exists():
            transaction.tags.add(*self.set_tags.all())
        
        transaction.save()


class NotificationSetting(TimestampedModel):
    """Настройки уведомлений пользователя"""
    CHANNEL_CHOICES = [
        ('email', 'Email'),
        ('telegram', 'Telegram'),
    ]

    FREQUENCY_CHOICES = [
        ('immediate', 'Сразу'),
        ('daily', 'Раз в день'),
        ('weekly', 'Раз в неделю'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notification_settings')
    channel = models.CharField(max_length=10, choices=CHANNEL_CHOICES, default='email')
    enabled = models.BooleanField(default=True)
    frequency = models.CharField(max_length=10, choices=FREQUENCY_CHOICES, default='immediate')
    
    # Пороги для триггеров
    budget_threshold_percent = models.IntegerField(default=80)  # Уведомление при 80% бюджета
    large_transaction_threshold = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    duplicate_detection_enabled = models.BooleanField(default=True)

    class Meta:
        unique_together = [['user', 'channel']]

    def __str__(self):
        return f"{self.user.username} - {self.channel}"

