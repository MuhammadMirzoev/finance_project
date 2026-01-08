"""
Кастомная аутентификация для админ-панели через токены
"""
from django.contrib.auth import authenticate, login
from django.shortcuts import redirect
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from rest_framework.authtoken.models import Token
from django.http import JsonResponse, HttpResponse
from django.template import loader
from django.contrib.admin.views.decorators import staff_member_required


@csrf_exempt
@require_http_methods(["GET", "POST"])
def admin_token_login(request):
    """
    Вход в админ-панель через токен.
    
    Если передан валидный токен в GET параметре, показываем форму входа.
    Токен используется как "ключ доступа" к форме, но вход выполняется по логину/паролю.
    
    GET: /admin/login/?token=fc0e2b3e256c1e0cc67189744257257e70c429e1
    POST: /admin/login/?token=YOUR_TOKEN (с username и password)
    """
    token_key = request.GET.get('token') or request.POST.get('token')
    
    # Если токен не передан, блокируем вход и показываем сообщение
    if not token_key:
        return HttpResponse("""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Доступ запрещён</title>
            <style>
                body { font-family: Arial, sans-serif; max-width: 500px; margin: 100px auto; padding: 20px; background: #f5f5f5; }
                .error-box { background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); text-align: center; }
                .error-icon { font-size: 48px; margin-bottom: 20px; }
                h2 { color: #d32f2f; margin-top: 0; }
                .info { background: #e3f2fd; padding: 15px; border-radius: 4px; margin-top: 20px; text-align: left; }
                .info strong { display: block; margin-bottom: 10px; color: #1976d2; }
                code { background: #f5f5f5; padding: 2px 6px; border-radius: 3px; font-family: monospace; }
            </style>
        </head>
        <body>
            <div class="error-box">
                <div class="error-icon">🔒</div>
                <h2>Доступ к админ-панели ограничен</h2>
                <p>Для входа в админ-панель требуется токен доступа.</p>
            </div>
        </body>
        </html>
        """, status=403)
    
    # Проверяем валидность токена
    try:
        token = Token.objects.get(key=token_key)
        token_user = token.user
        
        if not token_user.is_active:
            return HttpResponse("""
            <!DOCTYPE html>
            <html>
            <head>
                <title>Ошибка входа</title>
                <style>
                    body { font-family: Arial, sans-serif; max-width: 400px; margin: 100px auto; padding: 20px; }
                    .error { background: #f8d7da; color: #721c24; padding: 15px; border-radius: 4px; }
                </style>
            </head>
            <body>
                <div class="error">
                    <h2>Ошибка</h2>
                    <p>Пользователь неактивен.</p>
                </div>
            </body>
            </html>
            """, status=403)
        
        if not token_user.is_staff:
            return HttpResponse("""
            <!DOCTYPE html>
            <html>
            <head>
                <title>Ошибка входа</title>
                <style>
                    body { font-family: Arial, sans-serif; max-width: 400px; margin: 100px auto; padding: 20px; }
                    .error { background: #f8d7da; color: #721c24; padding: 15px; border-radius: 4px; }
                </style>
            </head>
            <body>
                <div class="error">
                    <h2>Ошибка</h2>
                    <p>У пользователя нет прав доступа к админ-панели.</p>
                </div>
            </body>
            </html>
            """, status=403)
        
    except Token.DoesNotExist:
        return HttpResponse("""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Ошибка входа</title>
            <style>
                body { font-family: Arial, sans-serif; max-width: 400px; margin: 100px auto; padding: 20px; }
                .error { background: #f8d7da; color: #721c24; padding: 15px; border-radius: 4px; }
            </style>
        </head>
        <body>
            <div class="error">
                <h2>Ошибка</h2>
                <p>Неверный токен.</p>
            </div>
        </body>
        </html>
        """, status=401)
    
    # Если POST запрос - обрабатываем вход
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        next_url = request.GET.get('next', '/admin/')
        
        if username and password:
            user = authenticate(request, username=username, password=password)
            if user is not None:
                if user.is_active and user.is_staff:
                    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                    return redirect(next_url)
                else:
                    error_message = "У вас нет прав доступа к админ-панели."
            else:
                error_message = "Неверное имя пользователя или пароль."
        else:
            error_message = "Пожалуйста, введите имя пользователя и пароль."
    else:
        error_message = None
    
    # Показываем форму входа (только если токен валиден)
    return HttpResponse(f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Вход в админ-панель</title>
        <style>
            body {{ font-family: Arial, sans-serif; max-width: 400px; margin: 100px auto; padding: 20px; background: #f5f5f5; }}
            .login-form {{ background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
            h2 {{ margin-top: 0; color: #417690; }}
            .form-group {{ margin-bottom: 15px; }}
            label {{ display: block; margin-bottom: 5px; font-weight: bold; color: #333; }}
            input[type="text"], input[type="password"] {{ width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 4px; box-sizing: border-box; font-size: 14px; }}
            button {{ background: #417690; color: white; padding: 10px 20px; border: none; border-radius: 4px; cursor: pointer; width: 100%; font-size: 16px; }}
            button:hover {{ background: #205067; }}
            .error {{ color: #d32f2f; margin-bottom: 15px; padding: 10px; background: #ffebee; border-radius: 4px; }}
            .info {{ background: #e3f2fd; padding: 15px; border-radius: 4px; margin-bottom: 20px; font-size: 13px; color: #1976d2; }}
            .info strong {{ display: block; margin-bottom: 5px; }}
        </style>
    </head>
    <body>
        <div class="login-form">
            <h2>Вход в админ-панель</h2>
            <div class="info">
                <strong>✓ Токен подтверждён</strong>
                Введите логин и пароль суперпользователя для входа
            </div>
            {f'<div class="error">{error_message}</div>' if error_message else ''}
            <form method="POST" action="?token={token_key}">
                <input type="hidden" name="token" value="{token_key}">
                <div class="form-group">
                    <label for="username">Имя пользователя:</label>
                    <input type="text" id="username" name="username" required autofocus>
                </div>
                <div class="form-group">
                    <label for="password">Пароль:</label>
                    <input type="password" id="password" name="password" required>
                </div>
                <button type="submit">Войти</button>
            </form>
        </div>
    </body>
    </html>
    """)

