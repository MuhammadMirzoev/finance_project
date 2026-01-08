"""
Celery tasks for finance app
"""
import csv
import hashlib
import io
from decimal import Decimal, InvalidOperation
from datetime import datetime
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from django.db.models import Sum
from .models import (
    Transaction, ImportBatch, Account, CategorizationRule,
    Budget, NotificationSetting, Merchant
)

# Опциональный импорт Celery
try:
    from celery import shared_task
except ImportError:
    # Если Celery не установлен, создаём заглушку для синхронного выполнения
    def shared_task(func):
        return func


@shared_task
def process_csv_import_task(batch_id):
    """Обработка импорта CSV файла (может выполняться синхронно если Celery не настроен)"""
    """Обработка импорта CSV файла"""
    batch = ImportBatch.objects.get(id=batch_id)
    batch.status = 'processing'
    batch.save()
    
    stats = {'new': 0, 'duplicates': 0, 'errors': 0}
    errors = []
    
    try:
        # Чтение файла из media или из поля batch
        # В реальном приложении файл должен быть сохранён в поле FileField
        # Здесь упрощённая версия - предполагаем, что данные в metadata
        csv_data = batch.metadata.get('csv_data', '')
        
        if not csv_data:
            raise ValueError("CSV data not found")
        
        # Парсинг CSV
        csv_file = io.StringIO(csv_data)
        reader = csv.DictReader(csv_file)
        
        # Маппинг колонок (по умолчанию или из настроек)
        column_mapping = batch.metadata.get('column_mapping', {
            'date': 'date',
            'amount': 'amount',
            'description': 'description',
            'currency': 'currency',
            'external_id': 'external_id'
        })
        
        for row_num, row in enumerate(reader, start=2):  # Начинаем с 2, т.к. первая строка - заголовок
            try:
                # Извлечение данных
                date_str = row.get(column_mapping.get('date', 'date'), '')
                amount_str = row.get(column_mapping.get('amount', 'amount'), '')
                description = row.get(column_mapping.get('description', 'description'), '')
                currency = row.get(column_mapping.get('currency', 'currency'), batch.account.currency)
                external_id = row.get(column_mapping.get('external_id', 'external_id'), '')
                
                # Парсинг даты
                try:
                    occurred_at = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S')
                except ValueError:
                    try:
                        occurred_at = datetime.strptime(date_str, '%Y-%m-%d')
                    except ValueError:
                        occurred_at = timezone.now()
                
                # Парсинг суммы
                try:
                    amount = Decimal(str(amount_str).replace(',', '.'))
                except (InvalidOperation, ValueError):
                    raise ValueError(f"Invalid amount: {amount_str}")
                
                # Определение типа транзакции
                transaction_type = 'expense' if amount < 0 else 'income'
                amount = abs(amount)
                
                # Генерация хеша для дедупликации
                import_hash_string = f"{occurred_at.isoformat()}{amount}{description}{external_id}{batch.account_id}"
                import_hash = hashlib.sha256(import_hash_string.encode()).hexdigest()
                
                # Проверка на дубликат
                existing = Transaction.objects.filter(
                    user=batch.user,
                    account=batch.account,
                    import_hash=import_hash
                ).first()
                
                if existing:
                    stats['duplicates'] += 1
                    continue
                
                # Проверка по external_id
                if external_id:
                    existing = Transaction.objects.filter(
                        user=batch.user,
                        account=batch.account,
                        external_id=external_id
                    ).first()
                    
                    if existing:
                        stats['duplicates'] += 1
                        continue
                
                # Создание транзакции
                transaction = Transaction.objects.create(
                    user=batch.user,
                    account=batch.account,
                    amount=amount,
                    currency=currency or batch.account.currency,
                    type=transaction_type,
                    occurred_at=occurred_at,
                    description=description,
                    external_id=external_id,
                    import_hash=import_hash,
                    status='confirmed',
                    metadata={'import_batch_id': batch.id}
                )
                
                # Применение правил категоризации
                apply_categorization_rules_to_transaction(transaction.id)
                
                stats['new'] += 1
                
            except Exception as e:
                stats['errors'] += 1
                errors.append({
                    'row': row_num,
                    'error': str(e),
                    'data': row
                })
        
        batch.status = 'completed'
        batch.finished_at = timezone.now()
        batch.stats = stats
        batch.errors = errors
        batch.save()
        
    except Exception as e:
        batch.status = 'failed'
        batch.finished_at = timezone.now()
        batch.errors.append({
            'row': 0,
            'error': f"Batch processing failed: {str(e)}"
        })
        batch.save()


@shared_task
def apply_categorization_rules_task(transaction_id):
    """Применение правил категоризации к транзакции"""
    try:
        transaction = Transaction.objects.get(id=transaction_id)
        apply_categorization_rules_to_transaction(transaction_id)
    except Transaction.DoesNotExist:
        pass


def apply_categorization_rules_to_transaction(transaction_id):
    """Вспомогательная функция для применения правил"""
    transaction = Transaction.objects.get(id=transaction_id)
    
    rules = CategorizationRule.objects.filter(
        user=transaction.user,
        is_active=True
    ).order_by('-priority')
    
    for rule in rules:
        if rule.matches(transaction):
            rule.apply(transaction)
            break  # Применяем только первое совпавшее правило


@shared_task
def check_budget_notifications_task(transaction_id):
    """Проверка превышения бюджета и отправка уведомлений"""
    try:
        transaction = Transaction.objects.get(id=transaction_id)
        
        if transaction.type != 'expense' or transaction.status != 'confirmed':
            return
        
        # Проверка бюджетов по категории
        if transaction.category:
            budgets = Budget.objects.filter(
                user=transaction.user,
                category=transaction.category,
                period_start__lte=transaction.occurred_at.date(),
                period='month'
            )
            
            for budget in budgets:
                if budget.is_exceeded:
                    send_budget_notification(transaction.user, budget, transaction)
                else:
                    setting = NotificationSetting.objects.filter(
                        user=budget.user,
                        channel='email',
                        enabled=True
                    ).first()
                    if setting and budget.spent_amount >= budget.limit_amount * (setting.budget_threshold_percent / 100):
                        send_budget_warning(transaction.user, budget, transaction)
        
        # Проверка общего бюджета
        general_budgets = Budget.objects.filter(
            user=transaction.user,
            category__isnull=True,
            period_start__lte=transaction.occurred_at.date(),
            period='month'
        )
        
        for budget in general_budgets:
            if budget.is_exceeded:
                send_budget_notification(transaction.user, budget, transaction)
    
    except Transaction.DoesNotExist:
        pass


@shared_task
def check_large_transaction_notification_task(transaction_id):
    """Проверка крупной транзакции и отправка уведомления"""
    try:
        transaction = Transaction.objects.get(id=transaction_id)
        
        setting = NotificationSetting.objects.filter(
            user=transaction.user,
            channel='email',
            enabled=True
        ).first()
        
        if not setting or not setting.large_transaction_threshold:
            return
        
        if abs(transaction.amount) >= setting.large_transaction_threshold:
            send_large_transaction_notification(transaction.user, transaction)
    
    except Transaction.DoesNotExist:
        pass


def send_budget_notification(user, budget, transaction):
    """Отправка уведомления о превышении бюджета"""
    setting = NotificationSetting.objects.filter(
        user=user,
        channel='email',
        enabled=True
    ).first()
    
    if not setting:
        return
    
    subject = f"Превышен бюджет: {budget.category.name if budget.category else 'Общий'}"
    message = f"""
    Превышен бюджет на {budget.period_start.strftime('%B %Y')}.
    
    Лимит: {budget.limit_amount} {budget.category.currency if budget.category else 'RUB'}
    Потрачено: {budget.spent_amount} {budget.category.currency if budget.category else 'RUB'}
    Превышение: {budget.spent_amount - budget.limit_amount} {budget.category.currency if budget.category else 'RUB'}
    
    Последняя транзакция:
    {transaction.description} - {transaction.amount} {transaction.currency}
    """
    
    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        fail_silently=True
    )


def send_budget_warning(user, budget, transaction):
    """Отправка предупреждения о приближении к лимиту бюджета"""
    setting = NotificationSetting.objects.filter(
        user=user,
        channel='email',
        enabled=True
    ).first()
    
    if not setting:
        return
    
    percent = (budget.spent_amount / budget.limit_amount) * 100
    
    subject = f"Бюджет почти исчерпан: {budget.category.name if budget.category else 'Общий'}"
    message = f"""
    Бюджет на {budget.period_start.strftime('%B %Y')} использован на {percent:.1f}%.
    
    Лимит: {budget.limit_amount} {budget.category.currency if budget.category else 'RUB'}
    Потрачено: {budget.spent_amount} {budget.category.currency if budget.category else 'RUB'}
    Остаток: {budget.remaining_amount} {budget.category.currency if budget.category else 'RUB'}
    """
    
    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        fail_silently=True
    )


def send_large_transaction_notification(user, transaction):
    """Отправка уведомления о крупной транзакции"""
    subject = f"Крупная транзакция: {transaction.amount} {transaction.currency}"
    message = f"""
    Зафиксирована крупная транзакция:
    
    Сумма: {transaction.amount} {transaction.currency}
    Описание: {transaction.description}
    Дата: {transaction.occurred_at.strftime('%d.%m.%Y %H:%M')}
    Счёт: {transaction.account.name}
    """
    
    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        fail_silently=True
    )

