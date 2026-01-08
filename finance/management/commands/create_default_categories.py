"""
Management command to create default categories
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from finance.models import Category


class Command(BaseCommand):
    help = 'Creates default categories for all users or a specific user'

    def add_arguments(self, parser):
        parser.add_argument(
            '--username',
            type=str,
            help='Username to create categories for (if not provided, creates for all users)',
        )

    def handle(self, *args, **options):
        default_categories = [
            # Доходы
            {'name': 'Зарплата', 'kind': 'income', 'parent': None},
            {'name': 'Подарки', 'kind': 'income', 'parent': None},
            {'name': 'Инвестиции', 'kind': 'income', 'parent': None},
            {'name': 'Прочее (доходы)', 'kind': 'income', 'parent': None},
            
            # Расходы
            {'name': 'Продукты', 'kind': 'expense', 'parent': None},
            {'name': 'Транспорт', 'kind': 'expense', 'parent': None},
            {'name': 'Жильё', 'kind': 'expense', 'parent': None},
            {'name': 'Развлечения', 'kind': 'expense', 'parent': None},
            {'name': 'Здоровье', 'kind': 'expense', 'parent': None},
            {'name': 'Одежда', 'kind': 'expense', 'parent': None},
            {'name': 'Образование', 'kind': 'expense', 'parent': None},
            {'name': 'Рестораны', 'kind': 'expense', 'parent': None},
            {'name': 'Подарки', 'kind': 'expense', 'parent': None},
            {'name': 'Прочее (расходы)', 'kind': 'expense', 'parent': None},
        ]

        username = options.get('username')
        
        if username:
            try:
                users = [User.objects.get(username=username)]
            except User.DoesNotExist:
                self.stdout.write(self.style.ERROR(f'User "{username}" not found'))
                return
        else:
            users = User.objects.all()

        for user in users:
            created_count = 0
            for cat_data in default_categories:
                category, created = Category.objects.get_or_create(
                    user=user,
                    name=cat_data['name'],
                    kind=cat_data['kind'],
                    defaults={
                        'is_system': True,
                        'parent': cat_data['parent']
                    }
                )
                if created:
                    created_count += 1

            self.stdout.write(
                self.style.SUCCESS(
                    f'Created {created_count} categories for user "{user.username}"'
                )
            )

