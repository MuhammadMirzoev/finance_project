"""
Demo data generator for testing
"""
from decimal import Decimal
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta, date
from finance.models import (
    Account, Category, Transaction, Budget, Goal, Tag, Merchant
)


def create_demo_data(username='demo', password='demo123'):
    """Создание демо-данных для пользователя"""
    user, created = User.objects.get_or_create(
        username=username,
        defaults={'email': f'{username}@example.com'}
    )
    if created:
        user.set_password(password)
        user.save()
    
    # Создание счёта
    account, _ = Account.objects.get_or_create(
        user=user,
        name='Основной счёт',
        defaults={
            'currency': 'RUB',
            'type': 'bank',
            'initial_balance': Decimal('50000.00')
        }
    )
    
    # Создание категорий
    categories = {}
    for cat_name, cat_kind in [
        ('Продукты', 'expense'),
        ('Транспорт', 'expense'),
        ('Развлечения', 'expense'),
        ('Зарплата', 'income'),
    ]:
        cat, _ = Category.objects.get_or_create(
            user=user,
            name=cat_name,
            kind=cat_kind,
            defaults={'is_system': True}
        )
        categories[cat_name] = cat
    
    # Создание мерчантов
    merchants = {}
    for merch_name in ['Магазин "Пятёрочка"', 'Метро', 'Кинотеатр', 'Работодатель']:
        merch, _ = Merchant.objects.get_or_create(
            user=user,
            name=merch_name
        )
        merchants[merch_name] = merch
    
    # Создание транзакций за последний месяц
    now = timezone.now()
    for i in range(30):
        transaction_date = now - timedelta(days=i)
        
        if i % 7 == 0:  # Доход раз в неделю
            Transaction.objects.get_or_create(
                user=user,
                account=account,
                amount=Decimal('50000.00'),
                type='income',
                occurred_at=transaction_date,
                defaults={
                    'description': 'Зарплата',
                    'category': categories.get('Зарплата'),
                    'merchant': merchants.get('Работодатель'),
                    'status': 'confirmed'
                }
            )
        else:  # Расходы
            if i % 3 == 0:
                cat = categories.get('Продукты')
                merch = merchants.get('Магазин "Пятёрочка"')
                amount = Decimal('1500.00')
                desc = 'Покупка продуктов'
            elif i % 5 == 0:
                cat = categories.get('Транспорт')
                merch = merchants.get('Метро')
                amount = Decimal('50.00')
                desc = 'Проезд на метро'
            else:
                cat = categories.get('Развлечения')
                merch = merchants.get('Кинотеатр')
                amount = Decimal('500.00')
                desc = 'Билет в кино'
            
            Transaction.objects.get_or_create(
                user=user,
                account=account,
                amount=amount,
                type='expense',
                occurred_at=transaction_date,
                description=desc,
                defaults={
                    'category': cat,
                    'merchant': merch,
                    'status': 'confirmed'
                }
            )
    
    # Создание бюджета
    Budget.objects.get_or_create(
        user=user,
        period='month',
        period_start=date.today().replace(day=1),
        category=categories.get('Продукты'),
        defaults={
            'limit_amount': Decimal('10000.00'),
            'rollover': False
        }
    )
    
    # Создание цели
    Goal.objects.get_or_create(
        user=user,
        name='Отпуск',
        defaults={
            'target_amount': Decimal('100000.00'),
            'target_date': date.today() + timedelta(days=180),
            'linked_account': account
        }
    )
    
    return user

