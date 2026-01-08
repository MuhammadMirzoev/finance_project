"""
Tests for finance app
"""
from decimal import Decimal
from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import date, timedelta
from .models import (
    Account, Category, Transaction, Transfer, Budget, Goal,
    CategorizationRule, Tag, Merchant
)


class AccountModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='testpass')
        self.account = Account.objects.create(
            user=self.user,
            name='Test Account',
            currency='RUB',
            initial_balance=Decimal('1000.00')
        )

    def test_account_creation(self):
        self.assertEqual(self.account.name, 'Test Account')
        self.assertEqual(self.account.currency, 'RUB')
        self.assertEqual(self.account.current_balance, Decimal('1000.00'))

    def test_account_balance_calculation(self):
        # Добавляем транзакцию дохода
        Transaction.objects.create(
            user=self.user,
            account=self.account,
            amount=Decimal('500.00'),
            type='income',
            status='confirmed'
        )
        self.assertEqual(self.account.current_balance, Decimal('1500.00'))

        # Добавляем транзакцию расхода
        Transaction.objects.create(
            user=self.user,
            account=self.account,
            amount=Decimal('200.00'),
            type='expense',
            status='confirmed'
        )
        self.assertEqual(self.account.current_balance, Decimal('1300.00'))


class TransactionModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='testpass')
        self.account = Account.objects.create(
            user=self.user,
            name='Test Account',
            currency='RUB'
        )

    def test_transaction_creation(self):
        transaction = Transaction.objects.create(
            user=self.user,
            account=self.account,
            amount=Decimal('100.00'),
            type='expense',
            description='Test transaction'
        )
        self.assertEqual(transaction.amount, Decimal('100.00'))
        self.assertEqual(transaction.currency, self.account.currency)

    def test_import_hash_generation(self):
        transaction = Transaction.objects.create(
            user=self.user,
            account=self.account,
            amount=Decimal('100.00'),
            type='expense',
            description='Test',
            external_id='EXT123'
        )
        hash1 = transaction.generate_import_hash()
        hash2 = transaction.generate_import_hash()
        self.assertEqual(hash1, hash2)


class TransferModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='testpass')
        self.account1 = Account.objects.create(
            user=self.user,
            name='Account 1',
            currency='RUB',
            initial_balance=Decimal('1000.00')
        )
        self.account2 = Account.objects.create(
            user=self.user,
            name='Account 2',
            currency='RUB',
            initial_balance=Decimal('500.00')
        )

    def test_transfer_creation(self):
        transfer = Transfer.objects.create(
            user=self.user,
            from_account=self.account1,
            to_account=self.account2,
            amount_from=Decimal('200.00'),
            amount_to=Decimal('200.00')
        )
        # Проверяем, что созданы две транзакции
        self.assertEqual(transfer.transactions.count(), 2)
        
        # Проверяем балансы
        self.assertEqual(self.account1.current_balance, Decimal('800.00'))
        self.assertEqual(self.account2.current_balance, Decimal('700.00'))


class BudgetModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='testpass')
        self.account = Account.objects.create(
            user=self.user,
            name='Test Account',
            currency='RUB'
        )
        self.category = Category.objects.create(
            user=self.user,
            name='Food',
            kind='expense'
        )
        self.budget = Budget.objects.create(
            user=self.user,
            period='month',
            period_start=date.today().replace(day=1),
            category=self.category,
            limit_amount=Decimal('5000.00')
        )

    def test_budget_spent_calculation(self):
        # Создаём транзакции расходов
        Transaction.objects.create(
            user=self.user,
            account=self.account,
            amount=Decimal('1000.00'),
            type='expense',
            category=self.category,
            status='confirmed',
            occurred_at=timezone.now()
        )
        Transaction.objects.create(
            user=self.user,
            account=self.account,
            amount=Decimal('2000.00'),
            type='expense',
            category=self.category,
            status='confirmed',
            occurred_at=timezone.now()
        )
        
        self.assertEqual(self.budget.spent_amount, Decimal('3000.00'))
        self.assertEqual(self.budget.remaining_amount, Decimal('2000.00'))
        self.assertFalse(self.budget.is_exceeded)

    def test_budget_exceeded(self):
        Transaction.objects.create(
            user=self.user,
            account=self.account,
            amount=Decimal('6000.00'),
            type='expense',
            category=self.category,
            status='confirmed',
            occurred_at=timezone.now()
        )
        
        self.assertTrue(self.budget.is_exceeded)


class CategorizationRuleTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='testpass')
        self.account = Account.objects.create(
            user=self.user,
            name='Test Account',
            currency='RUB'
        )
        self.category = Category.objects.create(
            user=self.user,
            name='Food',
            kind='expense'
        )
        self.rule = CategorizationRule.objects.create(
            user=self.user,
            condition='contains',
            pattern='магазин',
            set_category=self.category,
            priority=10
        )

    def test_rule_matches_contains(self):
        transaction = Transaction.objects.create(
            user=self.user,
            account=self.account,
            amount=Decimal('100.00'),
            type='expense',
            description='Покупка в магазине'
        )
        self.assertTrue(self.rule.matches(transaction))

    def test_rule_apply(self):
        transaction = Transaction.objects.create(
            user=self.user,
            account=self.account,
            amount=Decimal('100.00'),
            type='expense',
            description='Покупка в магазине'
        )
        self.rule.apply(transaction)
        transaction.refresh_from_db()
        self.assertEqual(transaction.category, self.category)


class GoalModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='testpass')
        self.account = Account.objects.create(
            user=self.user,
            name='Savings Account',
            currency='RUB',
            initial_balance=Decimal('10000.00')
        )
        self.goal = Goal.objects.create(
            user=self.user,
            name='Vacation',
            target_amount=Decimal('50000.00'),
            target_date=date.today() + timedelta(days=180),
            linked_account=self.account
        )

    def test_goal_progress_update(self):
        self.goal.update_progress()
        self.assertEqual(self.goal.current_progress, Decimal('10000.00'))
        
        # Добавляем транзакцию дохода
        Transaction.objects.create(
            user=self.user,
            account=self.account,
            amount=Decimal('5000.00'),
            type='income',
            status='confirmed'
        )
        
        self.goal.update_progress()
        self.assertEqual(self.goal.current_progress, Decimal('15000.00'))

