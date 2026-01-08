"""
Admin configuration for finance app
"""
from django.contrib import admin
from django.contrib import messages
from django.utils.html import format_html
from rest_framework.authtoken.models import Token
from .models import (
    Account, Category, Merchant, Tag, Transaction, Transfer,
    Budget, Goal, ImportBatch, CategorizationRule, NotificationSetting
)


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'currency', 'type', 'current_balance', 'is_archived']
    list_filter = ['currency', 'type', 'is_archived']
    search_fields = ['name', 'user__username']


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'kind', 'parent', 'is_system']
    list_filter = ['kind', 'is_system']
    search_fields = ['name']


@admin.register(Merchant)
class MerchantAdmin(admin.ModelAdmin):
    list_display = ['name', 'user']
    search_fields = ['name', 'aliases']


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ['name', 'user']
    search_fields = ['name']


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ['type', 'amount', 'currency', 'account', 'category', 'merchant', 'occurred_at', 'status']
    list_filter = ['type', 'status', 'currency', 'occurred_at']
    search_fields = ['description', 'external_id']
    date_hierarchy = 'occurred_at'


@admin.register(Transfer)
class TransferAdmin(admin.ModelAdmin):
    list_display = ['from_account', 'to_account', 'amount_from', 'amount_to', 'occurred_at']
    list_filter = ['occurred_at']
    date_hierarchy = 'occurred_at'


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ['user', 'period', 'period_start', 'category', 'limit_amount', 'spent_amount', 'remaining_amount']
    list_filter = ['period', 'period_start']
    search_fields = ['category__name']


@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'target_amount', 'current_progress', 'target_date', 'status']
    list_filter = ['status', 'target_date']
    search_fields = ['name']


@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = ['filename', 'user', 'account', 'status', 'started_at', 'finished_at']
    list_filter = ['status', 'source']
    readonly_fields = ['started_at', 'finished_at', 'stats', 'errors']


@admin.register(CategorizationRule)
class CategorizationRuleAdmin(admin.ModelAdmin):
    list_display = ['condition', 'pattern', 'set_category', 'priority', 'is_active']
    list_filter = ['condition', 'is_active']
    search_fields = ['pattern']


@admin.register(NotificationSetting)
class NotificationSettingAdmin(admin.ModelAdmin):
    list_display = ['user', 'channel', 'enabled', 'frequency']
    list_filter = ['channel', 'enabled']


# Кастомная админка для User с возможностью управления токенами
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User

class UserAdmin(BaseUserAdmin):
    """Расширенная админка пользователей с управлением токенами"""
    
    def get_token(self, obj):
        """Получить токен пользователя"""
        token, created = Token.objects.get_or_create(user=obj)
        return token.key
    get_token.short_description = 'API Token'
    
    def generate_token_link(self, obj):
        """Ссылка для входа в админку через токен"""
        token, created = Token.objects.get_or_create(user=obj)
        if obj.is_staff:
            return format_html('<a href="/admin/login/?token={}" target="_blank">Войти через токен</a>', token.key)
        return 'Сделайте пользователя staff'
    generate_token_link.short_description = 'Вход через токен'
    
    list_display = BaseUserAdmin.list_display + ('get_token', 'generate_token_link')
    readonly_fields = ('get_token', 'generate_token_link')
    
    fieldsets = BaseUserAdmin.fieldsets + (
        ('API Token', {
            'fields': ('get_token', 'generate_token_link'),
        }),
    )

# Перерегистрируем UserAdmin
admin.site.unregister(User)
admin.site.register(User, UserAdmin)

