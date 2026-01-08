"""
Management command to create demo data
"""
from django.core.management.base import BaseCommand
from finance.fixtures.demo_data import create_demo_data


class Command(BaseCommand):
    help = 'Creates demo data for testing'

    def add_arguments(self, parser):
        parser.add_argument(
            '--username',
            type=str,
            default='demo',
            help='Username for demo user',
        )
        parser.add_argument(
            '--password',
            type=str,
            default='demo123',
            help='Password for demo user',
        )

    def handle(self, *args, **options):
        username = options.get('username')
        password = options.get('password')
        
        user = create_demo_data(username=username, password=password)
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Demo data created for user "{user.username}" (password: {password})'
            )
        )

