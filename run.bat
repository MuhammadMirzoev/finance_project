@echo off
echo Запуск Personal Finance & Budgeting...
echo.

REM Проверка наличия Python
python --version >nul 2>&1
if errorlevel 1 (
    echo Ошибка: Python не найден. Установите Python 3.9+
    pause
    exit /b 1
)

REM Создание виртуального окружения если его нет
if not exist "venv" (
    echo Создание виртуального окружения...
    python -m venv venv
)

REM Активация виртуального окружения
call venv\Scripts\activate.bat

REM Установка зависимостей
echo Установка зависимостей...
pip install -r requirements.txt --quiet

REM Выполнение миграций
echo Выполнение миграций...
python manage.py migrate

REM Запуск сервера
echo.
echo Сервер запускается на http://localhost:8000
echo Нажмите Ctrl+C для остановки
echo.
python manage.py runserver

pause

