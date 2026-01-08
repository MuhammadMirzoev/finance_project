# Personal Finance & Budgeting

Веб-приложение для ведения личных финансов: доходы/расходы, бюджеты, цели, импорт выписок, отчёты, уведомления.

## Возможности

- ✅ Управление счетами и транзакциями
- ✅ Категории доходов и расходов
- ✅ Переводы между счетами
- ✅ Импорт выписок из CSV
- ✅ Автокатегоризация транзакций по правилам
- ✅ Бюджеты с отслеживанием план/факт
- ✅ Цели накоплений
- ✅ Отчёты и аналитика
- ✅ Уведомления по email
- ✅ REST API с документацией Swagger

## Технологии

- Django 4.2
- Django REST Framework
- PostgreSQL
- Redis
- Celery
- Docker & Docker Compose

## Быстрый старт

### Простая установка (рекомендуется для начала)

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

4. **Создайте категории по умолчанию:**
```bash
python manage.py create_default_categories
```

5. **Запустите сервер:**
```bash
python manage.py runserver
```

6. **Откройте http://localhost:8000**

По умолчанию используется SQLite (не требует дополнительной настройки). Все функции работают, включая импорт CSV (выполняется синхронно).

### Опционально: PostgreSQL и Celery

Если нужны PostgreSQL и фоновые задачи:

1. Установите PostgreSQL и Redis
2. Раскомментируйте соответствующие строки в `requirements.txt`
3. Установите зависимости: `pip install -r requirements.txt`
4. В `finance_project/settings.py` установите `USE_POSTGRES = True` и настройте подключение к БД
5. Запустите Celery в отдельном терминале: `celery -A finance_project worker -l info`

## API Документация

После запуска сервера доступна Swagger документация:
- http://localhost:8000/api/docs/

## Основные эндпоинты

- `POST /api/users/register/` - Регистрация пользователя
- `GET /api/users/me/` - Текущий пользователь
- `GET /api/accounts/` - Список счетов
- `GET /api/transactions/` - Список транзакций
- `POST /api/import-batches/upload_csv/` - Загрузка CSV
- `GET /api/dashboard/summary/` - Общая статистика
- `GET /api/dashboard/breakdown/` - Разбивка по категориям

## Структура проекта

```
finance_project/
├── finance/              # Основное приложение
│   ├── models.py        # Модели данных
│   ├── views.py         # API представления
│   ├── serializers.py   # Сериализаторы
│   ├── tasks.py         # Celery задачи
│   └── admin.py         # Админ-панель
├── finance_project/     # Настройки проекта
│   ├── settings.py
│   └── urls.py
└── requirements.txt
```

## Тестирование

```bash
python manage.py test
```

## Развёртывание

Для production используйте:
- Gunicorn вместо runserver
- Nginx как reverse proxy
- SSL сертификаты
- Настройте переменные окружения для безопасности

## Лицензия

MIT

