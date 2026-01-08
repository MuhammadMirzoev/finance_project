#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
from django.core.management import execute_from_command_line


def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'finance_project.settings')

    # Если запускаем runserver – добавляем адрес и порт из env, если их нет
    if len(sys.argv) > 1 and sys.argv[1] == "runserver" and len(sys.argv) == 2:
        host = os.environ.get("HOST", "0.0.0.0")
        port = os.environ.get("PORT", "8000")
        sys.argv.append(f"{host}:{port}")

    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
