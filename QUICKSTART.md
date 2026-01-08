# Быстрый старт

## Установка и запуск (обычный способ)

### Требования
- Python 3.9+
- pip

### Шаги установки

1. **Установите зависимости:**
```bash
pip install -r requirements.txt
```

2. **Выполните миграции:**
```bash
python manage.py migrate
```

3. **Создайте суперпользователя:**
```bash
python manage.py createsuperuser
```
Введите имя пользователя, email и пароль.

4. **Создайте категории по умолчанию:**
```bash
python manage.py create_default_categories
```

5. **Опционально: создайте демо-данные:**
```bash
python manage.py create_demo_data
```

6. **Запустите сервер разработки:**
```bash
python manage.py runserver
```

7. **Откройте в браузере:**
   - Веб-интерфейс: http://localhost:8000
   - API документация: http://localhost:8000/api/docs/
   - Админ-панель: http://localhost:8000/admin/

### Примечание о Celery (опционально)

Для фоновой обработки импорта CSV и уведомлений можно запустить Celery:

```bash
# В отдельном терминале
celery -A finance_project worker -l info
```

Если Celery не запущен, импорт CSV будет работать синхронно (может быть медленнее для больших файлов).

### Использование с PostgreSQL (опционально)

По умолчанию используется SQLite. Для использования PostgreSQL:

1. Установите PostgreSQL
2. Создайте базу данных
3. Обновите настройки в `finance_project/settings.py`:
```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'finance_db',
        'USER': 'your_user',
        'PASSWORD': 'your_password',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}
```

## Использование API

### Регистрация пользователя
```bash
curl -X POST http://localhost:8000/api/users/register/ \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "email": "test@example.com",
    "password": "testpass123",
    "password_confirm": "testpass123"
  }'
```

### Получение токена (через админ-панель или API)
После регистрации токен будет возвращён в ответе. Используйте его для аутентификации:

```bash
curl -H "Authorization: Token YOUR_TOKEN" \
  http://localhost:8000/api/accounts/
```

### Создание счёта
```bash
curl -X POST http://localhost:8000/api/accounts/ \
  -H "Authorization: Token YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Основной счёт",
    "currency": "RUB",
    "type": "bank",
    "initial_balance": 10000
  }'
```

### Добавление транзакции
```bash
curl -X POST http://localhost:8000/api/transactions/ \
  -H "Authorization: Token YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "account": 1,
    "amount": 1000,
    "type": "expense",
    "description": "Покупка продуктов",
    "occurred_at": "2024-01-15T10:30:00Z"
  }'
```

### Импорт CSV
```bash
curl -X POST http://localhost:8000/api/import-batches/upload_csv/ \
  -H "Authorization: Token YOUR_TOKEN" \
  -F "file=@example_transactions.csv" \
  -F "account_id=1"
```

## Структура проекта

- `finance/` - основное приложение Django
  - `models.py` - модели данных
  - `views.py` - API представления
  - `serializers.py` - сериализаторы DRF
  - `tasks.py` - задачи Celery
  - `admin.py` - админ-панель
- `finance_project/` - настройки проекта
- `templates/` - HTML шаблоны
- `docker-compose.yml` - конфигурация Docker
- `requirements.txt` - зависимости Python

## Основные функции

✅ Управление счетами и транзакциями  
✅ Категории доходов и расходов  
✅ Переводы между счетами  
✅ Импорт CSV выписок  
✅ Автокатегоризация по правилам  
✅ Бюджеты с отслеживанием  
✅ Цели накоплений  
✅ Отчёты и аналитика  
✅ Уведомления по email  

## Дополнительная информация

См. `README.md` для подробной документации.

