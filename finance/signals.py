"""
Signals for finance app
"""
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from .models import Transfer, Transaction, Goal


@receiver(post_save, sender=Transfer)
def create_transfer_transactions(sender, instance, created, **kwargs):
    """Автоматическое создание транзакций при создании перевода"""
    if created and not instance.transactions.exists():
        instance.create_transactions()


@receiver(post_save, sender=Transaction)
def apply_categorization_rules(sender, instance, created, **kwargs):
    """Применение правил автокатегоризации к новой транзакции"""
    if created and instance.status == 'confirmed':
        from .tasks import apply_categorization_rules_task
        try:
            apply_categorization_rules_task.delay(instance.id)
        except Exception:
            # Если Celery не настроен, выполняем синхронно
            apply_categorization_rules_task(instance.id)


@receiver(post_save, sender=Transaction)
def check_budget_exceeded(sender, instance, created, **kwargs):
    """Проверка превышения бюджета после создания транзакции"""
    if created and instance.type == 'expense' and instance.status == 'confirmed':
        from .tasks import check_budget_notifications_task
        try:
            check_budget_notifications_task.delay(instance.id)
        except Exception:
            check_budget_notifications_task(instance.id)


@receiver(post_save, sender=Transaction)
def check_large_transaction(sender, instance, created, **kwargs):
    """Проверка крупной транзакции"""
    if created and instance.status == 'confirmed':
        from .tasks import check_large_transaction_notification_task
        try:
            check_large_transaction_notification_task.delay(instance.id)
        except Exception:
            check_large_transaction_notification_task(instance.id)


@receiver(post_save, sender=Transaction)
def update_goal_progress(sender, instance, created, **kwargs):
    """Обновление прогресса целей при изменении транзакций"""
    if created and instance.type == 'income' and instance.status == 'confirmed':
        goals = Goal.objects.filter(
            user=instance.user,
            tag__in=instance.tags.all()
        )
        for goal in goals:
            goal.update_progress()

