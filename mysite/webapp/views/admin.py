
from django.shortcuts import render # type: ignore
from django.views import View # type: ignore
from django.utils import timezone # type: ignore
from ..decorators import role_required
from django.utils.decorators import method_decorator # type: ignore
from .. import view
        
class AdminDashboardView(View):
    """Панель администратора"""
    @method_decorator(role_required(['admin']))
    def get(self, request):
        # Получаем статистику из базы
        try:
            # Общая статистика
            total_users = view.execute_sql_query("SELECT COUNT(*) as count FROM users")[0]['count']
            total_characters = view.execute_sql_query("SELECT COUNT(*) as count FROM characters")[0]['count']
            total_homebrew = view.execute_sql_query("SELECT COUNT(*) as count FROM homebrew_entities")[0]['count']
            active_sessions = view.execute_sql_query("SELECT COUNT(*) as count FROM user_sessions WHERE logout_date IS NULL")[0]['count']
            
            # Статистика за сегодня
            today = timezone.now().strftime('%Y-%m-%d')
            new_users_today = view.execute_sql_query(
                "SELECT COUNT(*) as count FROM users WHERE CAST(registration_date as DATE) = %s", 
                [today]
            )[0]['count']

            new_characters_today = view.execute_sql_query(
                "SELECT COUNT(*) as count FROM characters WHERE CAST(created_date as DATE) = %s", 
                [today]
            )[0]['count']

            new_homebrew_today = view.execute_sql_query(
                "SELECT COUNT(*) as count FROM homebrew_entities WHERE CAST(created_date as DATE) = %s", 
                [today]
            )[0]['count']
            
            # Последние активности
            recent_activities = view.execute_sql_query("""
                SELECT TOP 10 us.user_id, us.login_date, us.logout_date, u.user_type
                FROM user_sessions us
                LEFT JOIN (SELECT DISTINCT user_id, 
                    CASE 
                        WHEN user_id IN (40212) THEN 'admin'
                        WHEN user_id IN (40213, 40214) THEN 'moderator'
                        ELSE 'user'
                    END as user_type
                FROM users) u ON us.user_id = u.user_id
                ORDER BY us.login_date DESC
            """)
            
        except Exception as e:
            total_users = total_characters = total_homebrew = active_sessions = new_users_today = 0
            recent_activities = []
            print(f"Error fetching admin stats: {e}")
        
        context = {
            'total_users': total_users,
            'total_characters': total_characters,
            'total_homebrew': total_homebrew,
            'active_sessions': active_sessions,
            'new_users_today': new_users_today,
            'new_characters_today':new_characters_today,
            'new_homebrew_today':new_homebrew_today,
            'recent_activities': recent_activities,
            'user_id': request.session.get('user_id'),
            'user_type': request.session.get('user_type'),
            'user_name': request.session.get('user_name'),
        }
        return render(request, 'admin/dashboard.html', context)

class AdminUserStatsView(View):
    """Статистика пользователей с пагинацией"""
    @method_decorator(role_required(['admin']))
    def get(self, request):
        page = request.GET.get('page', 1)
        per_page = request.GET.get('per_page', 20)
        
        # Получаем фильтры из GET параметров
        filters = {}
        if request.GET.get('system_id'):
            filters['system_id'] = request.GET.get('system_id')
        if request.GET.get('min_characters'):
            filters['min_characters'] = int(request.GET.get('min_characters'))
        if request.GET.get('has_homebrew'):
            filters['has_homebrew'] = True
        if request.GET.get('active_only'):
            filters['active_only'] = True
        
        try:
            # Получаем данные с пагинацией
            if filters:
                data = view.get_filtered_user_stats(filters, page=int(page), per_page=int(per_page))
            else:
                data = view.get_user_statistics_paginated(page=int(page), per_page=int(per_page))
            
            # Получаем список систем для фильтра
            systems = view.execute_sql_query("""
                SELECT DISTINCT gs.system_id, gs.created_date, gs.is_active
                FROM game_systems gs
                WHERE gs.is_active = 1
                ORDER BY gs.system_id
            """)
            
        except Exception as e:
            data = {'data': [], 'total': 0, 'page': 1, 'per_page': int(per_page), 'pages': 0}
            systems = []
            print(f"Error fetching user stats: {e}")
        
        context = {
            'user_stats': data['data'],
            'total_count': data['total'],
            'current_page': data['page'],
            'per_page': data['per_page'],
            'total_pages': data['pages'],
            'start_index': data['page']*data['per_page'] - data['per_page'] + 1,
            'end_index': data['page']*data['per_page'],
            'systems': systems,
            'filters': filters,
            'user_id': request.session.get('user_id'),
            'user_type': request.session.get('user_type'),
            'user_name': request.session.get('user_name'),
        }
        return render(request, 'admin/user_stats.html', context)

class AdminSessionStatsView(View):
    """Статистика сессий с пагинацией"""
    @method_decorator(role_required(['admin']))
    def get(self, request):
        page = request.GET.get('page', 1)
        per_page = request.GET.get('per_page', 20)
        
        # Получаем фильтры из GET параметров
        filters = {}
        if request.GET.get('date_from'):
            filters['date_from'] = request.GET.get('date_from')
        if request.GET.get('date_to'):
            filters['date_to'] = request.GET.get('date_to')
        if request.GET.get('active_only'):
            filters['active_only'] = request.GET.get('active_only')
        
        
        try:
            # Получаем данные с пагинацией
            if filters:
                data = view.get_filtered_session_stats(filters, page=int(page), per_page=int(per_page))
            else:
                data = view.get_session_statistics_paginated(page=int(page), per_page=int(per_page))
            
            # Статистика по сессиям
            session_stats = view.execute_sql_query("""
                SELECT 
                    COUNT(*) as total_sessions,
                    COUNT(CASE WHEN logout_date IS NULL THEN 1 END) as active_sessions,
                    AVG(DATEDIFF(MINUTE, login_date, logout_date)) as avg_duration,
                    MAX(DATEDIFF(MINUTE, login_date, logout_date)) as max_duration,
                    MIN(DATEDIFF(MINUTE, login_date, logout_date)) as min_duration
                FROM user_sessions
                
            """)[0] if view.execute_sql_query("""
                SELECT 
                    COUNT(*) as total_sessions,
                    COUNT(CASE WHEN logout_date IS NULL THEN 1 END) as active_sessions,
                    AVG(DATEDIFF(MINUTE, login_date, logout_date)) as avg_duration,
                    MAX(DATEDIFF(MINUTE, login_date, logout_date)) as max_duration,
                    MIN(DATEDIFF(MINUTE, login_date, logout_date)) as min_duration
                FROM user_sessions
                
            """) else {}
            
        except Exception as e:
            data = {'data': [], 'total': 0, 'page': 1, 'per_page': int(per_page), 'pages': 0}
            session_stats = {}
            print(f"Error fetching session stats: {e}")
        
        context = {
            'session_stats': data['data'],
            'total_count': data['total'],
            'current_page': data['page'],
            'per_page': data['per_page'],
            'total_pages': data['pages'],
            'start_index': data['page']*data['per_page'] - data['per_page'] + 1,
            'end_index': data['page']*data['per_page'],
            'filters': filters,
            'session_summary': session_stats,
            'user_id': request.session.get('user_id'),
            'user_type': request.session.get('user_type'),
            'user_name': request.session.get('user_name'),
        }
        return render(request, 'admin/session_stats.html', context)
