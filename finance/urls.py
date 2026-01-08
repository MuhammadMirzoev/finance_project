"""
URLs for finance API
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    UserViewSet, AccountViewSet, CategoryViewSet, MerchantViewSet,
    TagViewSet, TransactionViewSet, TransferViewSet, BudgetViewSet,
    GoalViewSet, ImportBatchViewSet, CategorizationRuleViewSet,
    NotificationSettingViewSet, DashboardViewSet
)

router = DefaultRouter()
router.register(r'users', UserViewSet, basename='user')
router.register(r'accounts', AccountViewSet, basename='account')
router.register(r'categories', CategoryViewSet, basename='category')
router.register(r'merchants', MerchantViewSet, basename='merchant')
router.register(r'tags', TagViewSet, basename='tag')
router.register(r'transactions', TransactionViewSet, basename='transaction')
router.register(r'transfers', TransferViewSet, basename='transfer')
router.register(r'budgets', BudgetViewSet, basename='budget')
router.register(r'goals', GoalViewSet, basename='goal')
router.register(r'import-batches', ImportBatchViewSet, basename='import-batch')
router.register(r'categorization-rules', CategorizationRuleViewSet, basename='categorization-rule')
router.register(r'notification-settings', NotificationSettingViewSet, basename='notification-setting')
router.register(r'dashboard', DashboardViewSet, basename='dashboard')

urlpatterns = [
    path('', include(router.urls)),
]

