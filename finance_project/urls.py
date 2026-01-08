"""
URL configuration for finance_project project.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from finance.web_views import index, transactions, accounts, budgets, goals, import_page, reports
from finance.admin_auth import admin_token_login
from finance.web_auth import user_login, user_logout, user_profile

urlpatterns = [
    # Токен-аутентификация для админки (должен быть перед стандартным admin)
    path('admin/login/', admin_token_login, name='admin_token_login'),
    path('admin/', admin.site.urls),
    path('api/auth/', include('rest_framework.urls')),
    path('api/', include('finance.urls')),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    # Аутентификация для веб-интерфейса
    path('login/', user_login, name='user_login'),
    path('logout/', user_logout, name='user_logout'),
    path('profile/', user_profile, name='user_profile'),
    # Web pages
    path('', index, name='index'),
    path('transactions/', transactions, name='transactions'),
    path('accounts/', accounts, name='accounts'),
    path('budgets/', budgets, name='budgets'),
    path('goals/', goals, name='goals'),
    path('import/', import_page, name='import'),
    path('reports/', reports, name='reports'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

