#!/bin/bash

echo "Запуск Personal Finance & Budgeting..."
echo

# Проверка наличия Python
if ! command -v python3 &> /dev/null; then
    echo "Ошибка: Python3 не найден. Установите Python 3.9+"
    exit 1
fi

# Создание виртуального окружения если его нет
if [ ! -d "venv" ]; then
    echo "Создание виртуального окружения..."
    python3 -m venv venv
fi

# Активация виртуального окружения
source venv/bin/activate

# Установка зависимостей
echo "Установка зависимостей..."
pip install -r requirements.txt --quiet

# Выполнение миграций
echo "Выполнение миграций..."
python manage.py migrate

# Запуск сервера
echo
echo "Сервер запускается на http://localhost:8000"
echo "Нажмите Ctrl+C для остановки"
echo
python manage.py runserver

