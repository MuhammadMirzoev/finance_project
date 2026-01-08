"""
Аутентификация для веб-интерфейса (обычных пользователей)
"""
from django.contrib.auth import authenticate, login
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from rest_framework.authtoken.models import Token


def user_login(request):
    """Форма входа для обычных пользователей (не staff, не superuser)"""
    if request.user.is_authenticated:
        return redirect('index')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        next_url = request.GET.get('next', '/')
        
        if username and password:
            user = authenticate(request, username=username, password=password)
            if user is not None:
                # Проверяем, что это НЕ staff/superuser
                if user.is_staff or user.is_superuser:
                    messages.error(
                        request, 
                        'Суперпользователи и администраторы должны входить через админ-панель с токеном. '
                    )
                    return render(request, 'login.html')
                
                if user.is_active:
                    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                    # Сохраняем токен в localStorage через JavaScript
                    token, created = Token.objects.get_or_create(user=user)
                    messages.success(request, f'Добро пожаловать, {user.username}!')
                    response = redirect(next_url)
                    # Можно установить cookie с токеном для API
                    response.set_cookie('api_token', token.key, max_age=60*60*24*30)  # 30 дней
                    return response
                else:
                    messages.error(request, 'Ваш аккаунт неактивен.')
            else:
                messages.error(request, 'Неверное имя пользователя или пароль.')
        else:
            messages.error(request, 'Пожалуйста, введите имя пользователя и пароль.')
    
    return render(request, 'login.html')


def user_logout(request):
    """Выход пользователя"""
    from django.contrib.auth import logout
    logout(request)
    messages.success(request, 'Вы успешно вышли из системы.')
    return redirect('user_login')


@login_required
def user_profile(request):
    """Профиль пользователя с токеном"""
    token, created = Token.objects.get_or_create(user=request.user)
    return render(request, 'profile.html', {
        'token': token.key,
        'user': request.user
    })

