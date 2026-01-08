# Импорт Celery только если он настроен
import os
USE_CELERY = os.getenv('USE_CELERY', 'False') == 'True'
if USE_CELERY:
    from .celery import app as celery_app
    __all__ = ('celery_app',)
else:
    __all__ = ()

