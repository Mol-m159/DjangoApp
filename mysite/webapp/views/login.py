from ..view import *

class LoginView(View):
    """Страница входа"""
    def get(self, request):
        if request.session.get('user_id'):
            return redirect('dashboard')
        return render(request, 'auth/login.html')
    
    def post(self, request):
        user_id = request.POST.get('user_id')
        user_type = request.POST.get('user_type')
        
        if user_id and user_type:
            try:
                user_id_int = int(user_id)
                
                # Проверяем существование пользователя в базе
                user = get_user_by_id(user_id_int)
                if not user:
                    # Создаем нового пользователя, если не существует
                    current_date = timezone.now().strftime('%Y-%m-%d %H:%M:%S')
                    query = """
                        INSERT INTO users (user_id, registration_date, last_activity_date)
                        VALUES (%s, %s, %s)
                    """
                    execute_sql_query(query, [user_id_int, current_date, current_date], fetch=False)
                    messages.info(request, 'Новый пользователь зарегистрирован')
                
                # Сохраняем данные в сессии Django
                request.session['user_id'] = user_id_int
                request.session['user_type'] = user_type
                request.session['user_name'] = f"{user_type.capitalize()} #{user_id}"
                
                # Создаем сессию в базе
                session_date = timezone.now().strftime('%Y-%m-%d %H:%M:%S')
                session_query = """
                    INSERT INTO user_sessions (user_id, login_date)
                    VALUES (%s, %s)
                """
                execute_sql_query(session_query, [user_id_int, session_date], fetch=False)
                
                messages.success(request, 'Вы успешно вошли в систему')
                return redirect('dashboard')
                
            except ValueError:
                messages.error(request, 'ID пользователя должен быть числом')
            except Exception as e:
                messages.error(request, f'Ошибка входа: {str(e)}')
        
        messages.error(request, 'Пожалуйста, заполните все поля')
        return redirect('login')

class LogoutView(View):
    """Выход из системы"""
    def get(self, request):
        user_id = request.session.get('user_id')
        
        if user_id:
            # Обновляем сессию в базе
            try:
                logout_date = timezone.now().strftime('%Y-%m-%d %H:%M:%S')
                query = """
                    UPDATE user_sessions 
                    SET logout_date = %s 
                    WHERE user_id = %s AND logout_date IS NULL
                """
                execute_sql_query(query, [logout_date, user_id], fetch=False)
            except Exception as e:
                print(f"Error updating session: {e}")
        
        # Очищаем сессию Django
        request.session.flush()
        messages.success(request, 'Вы вышли из системы')
        return redirect('login')
