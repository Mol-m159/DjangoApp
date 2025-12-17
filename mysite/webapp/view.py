import requests
import json
from django.shortcuts import render, redirect
from django.contrib import messages
from django.views import View
from django.conf import settings
from django.utils import timezone
from django.db import connection
from django.http import JsonResponse
from .decorators import role_required, login_required
from django.utils.decorators import method_decorator
from .models import UserSession
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

# ================== УТИЛИТЫ ДЛЯ РАБОТЫ С БАЗОЙ ==================

def execute_sql_query(query, params=None, fetch=True):
    """Выполняет SQL запрос к базе данных"""
    try:
        with connection.cursor() as cursor:
            cursor.execute(query, params or ())
            if fetch:
                columns = [col[0] for col in cursor.description]
                results = []
                for row in cursor.fetchall():
                    result = {}
                    for i, col in enumerate(columns):
                        result[col] = row[i]
                    results.append(result)
                return results
            else:
                connection.commit()
                return cursor.rowcount
    except Exception as e:
        print(f"SQL Error: {e}")
        return []

def get_user_by_id(user_id):
    """Получает пользователя по ID"""
    query = """
        SELECT user_id, registration_date, last_activity_date 
        FROM users 
        WHERE user_id = %s
    """
    results = execute_sql_query(query, [user_id])
    return results[0] if results else None

def get_active_systems():
    """Получает активные игровые системы"""
    query = """
        SELECT system_id, created_date, is_active 
        FROM game_systems 
        WHERE is_active = 1
        ORDER BY system_id
    """
    return execute_sql_query(query)

def get_user_characters(user_id):
    """Получает персонажей пользователя"""
    query = """
        SELECT character_id, user_id, system_id, created_date, last_modified_date 
        FROM characters 
        WHERE user_id = %s
        ORDER BY created_date DESC
    """
    return execute_sql_query(query, [user_id])

def get_user_homebrew(user_id):
    """Получает homebrew пользователя"""
    query = """
        SELECT entity_id, author_id, system_id, entity_type, 
               created_date, status 
        FROM homebrew_entities 
        WHERE author_id = %s
        ORDER BY created_date DESC
    """
    return execute_sql_query(query, [user_id])

def get_homebrew_by_id(entity_id):
    """Получает homebrew по ID"""
    query = """
        SELECT he.entity_id, he.author_id, he.system_id, he.entity_type,
               he.created_date, he.status, u.registration_date,
               gs.created_date as system_created,
               COUNT(ev.view_id) as view_count
        FROM homebrew_entities he
        LEFT JOIN users u ON he.author_id = u.user_id
        LEFT JOIN game_systems gs ON he.system_id = gs.system_id
        LEFT JOIN entity_views ev ON he.entity_id = ev.entity_id
        WHERE he.entity_id = %s
        GROUP BY he.entity_id, he.author_id, he.system_id, he.entity_type,
                 he.created_date, he.status, u.registration_date, gs.created_date
    """
    results = execute_sql_query(query, [entity_id])
    return results[0] if results else None

def get_moderation_queue():
    """Получает очередь на модерацию"""
    query = """
        SELECT he.entity_id, he.entity_type, he.author_id, 
               he.created_date, he.status,
               u.registration_date as author_registration,
               COUNT(hev.edit_id) as version_count,
               DATEDIFF(day, he.created_date, GETDATE()) as days_in_queue
        FROM homebrew_entities he
        JOIN users u ON he.author_id = u.user_id
        LEFT JOIN homebrew_edits hev ON he.entity_id = hev.entity_id
        WHERE he.status = 'moderation'
        GROUP BY he.entity_id, he.entity_type, he.author_id, 
                 he.created_date, he.status, u.registration_date
        ORDER BY he.created_date ASC
    """
    return execute_sql_query(query)

#def get_user_statistics():
    """Получает статистику пользователей (для админа)"""
    query = """
        WITH UserData AS (
            SELECT u.user_id, c.system_id, c.character_id, NULL as entity_id, u.last_activity_date
            FROM users u
            LEFT JOIN characters c ON u.user_id = c.user_id
            INNER JOIN game_systems gs ON gs.system_id = c.system_id AND gs.is_active = 1
            UNION ALL 
            SELECT u.user_id, he.system_id, NULL as character_id, he.entity_id, u.last_activity_date
            FROM users u
            LEFT JOIN homebrew_entities he ON u.user_id = he.author_id
            INNER JOIN game_systems gs ON gs.system_id = he.system_id AND gs.is_active = 1
        )
        SELECT user_id, system_id,
            COUNT(DISTINCT character_id) as character_count,
            COUNT(DISTINCT entity_id) as homebrew_count,
            MAX(last_activity_date) as last_activity
        FROM UserData
        GROUP BY user_id, system_id
        ORDER BY character_count DESC, homebrew_count DESC;

    """
    return execute_sql_query(query)

def get_session_statistics():
    """Получает статистику сессий (для админа)"""
    query = """
        WITH SessionData AS (
            SELECT 
                u.user_id,
                us.session_id,
                us.login_date,
                us.logout_date,
                DATEDIFF(SECOND, us.login_date, us.logout_date) as session_duration_seconds,
                DATEDIFF(MINUTE, us.login_date, us.logout_date) as session_duration_minutes
            FROM user_sessions us
            JOIN users u ON us.user_id = u.user_id
        ),
        CharacterEdits AS (
            SELECT 
                sd.session_id,
                COUNT(DISTINCT c.character_id) as characters_edited
            FROM SessionData sd
            INNER JOIN characters c ON sd.user_id = c.user_id 
                AND c.last_modified_date BETWEEN sd.login_date AND sd.logout_date
            GROUP BY sd.session_id
        ),
        EntityViews AS (
            SELECT 
                sd.session_id,
                COUNT(DISTINCT ev.view_id) as entities_viewed
            FROM SessionData sd
            INNER JOIN entity_views ev ON sd.user_id = ev.user_id
                AND ev.view_date BETWEEN sd.login_date AND sd.logout_date
            GROUP BY sd.session_id
        )
        SELECT 
            sd.*,
            COALESCE(ce.characters_edited, 0) as characters_edited,
            COALESCE(ev.entities_viewed, 0) as entities_viewed
        FROM SessionData sd
        LEFT JOIN CharacterEdits ce ON sd.session_id = ce.session_id
        LEFT JOIN EntityViews ev ON sd.session_id = ev.session_id
        ORDER BY sd.session_id DESC;

    """
    return execute_sql_query(query)

def get_character_edits(character_id):
    """Получает историю изменений персонажа"""
    query = """
        SELECT edit_id, character_id, edit_date, edit_type
        FROM character_edits
        WHERE character_id = %s
        ORDER BY edit_date DESC
    """
    return execute_sql_query(query, [character_id])

def get_homebrew_edits(entity_id):
    """Получает историю изменений homebrew"""
    query = """
        SELECT edit_id, entity_id, edit_date, version_number
        FROM homebrew_edits
        WHERE entity_id = %s
        ORDER BY version_number DESC
    """
    return execute_sql_query(query, [entity_id])

def get_homebrew_moderation_history(entity_id):
    """Получает историю модерации homebrew"""
    query = """
        SELECT moderation_id, moderator_id, entity_id, 
               moderation_date, old_status, new_status
        FROM homebrew_moderations
        WHERE entity_id = %s
        ORDER BY moderation_date DESC
    """
    return execute_sql_query(query, [entity_id])

def get_user_notifications(user_id):
    """Получает уведомления пользователя"""
    query = """
        SELECT n.notification_id, n.user_id, n.created_date, 
               n.notification_type
        FROM notifications n
        WHERE n.user_id = %s
        ORDER BY n.created_date DESC
    """
    return execute_sql_query(query, [user_id])

def create_character(user_id, system_id, character_name=None):
    """Создает нового персонажа"""
    try:
        current_date = timezone.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Вставляем персонажа
        query1 = """
            INSERT INTO characters (user_id, system_id, created_date, last_modified_date)
            VALUES (%s, %s, %s, %s)
        """
        with connection.cursor() as cursor:
            cursor.execute(query1, [user_id, system_id, current_date, current_date])
            character_id = cursor.lastrowid
        
        # Вставляем запись о создании
        query2 = """
            INSERT INTO character_edits (character_id, edit_date, edit_type)
            VALUES (%s, %s, 'creation')
        """
        execute_sql_query(query2, [character_id, current_date], fetch=False)
        
        # Обновляем активность пользователя
        query3 = """
            UPDATE users SET last_activity_date = %s WHERE user_id = %s
        """
        execute_sql_query(query3, [current_date, user_id], fetch=False)
        
        connection.commit()
        return character_id
    except Exception as e:
        connection.rollback()
        raise e

def create_homebrew(author_id, system_id, entity_type, title, description, content):
    """Создает новый homebrew"""
    try:
        current_date = timezone.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Вставляем homebrew
        query1 = """
            INSERT INTO homebrew_entities 
            (author_id, system_id, entity_type, created_date, status)
            VALUES (%s, %s, %s, %s, 'draft')
        """
        with connection.cursor() as cursor:
            cursor.execute(query1, [author_id, system_id, entity_type, current_date])
            entity_id = cursor.lastrowid
        
        # Вставляем первую версию
        query2 = """
            INSERT INTO homebrew_edits (entity_id, edit_date, version_number)
            VALUES (%s, %s, 1)
        """
        execute_sql_query(query2, [entity_id, current_date], fetch=False)
        
        # Обновляем активность пользователя
        query3 = """
            UPDATE users SET last_activity_date = %s WHERE user_id = %s
        """
        execute_sql_query(query3, [current_date, author_id], fetch=False)
        
        connection.commit()
        return entity_id
    except Exception as e:
        connection.rollback()
        raise e

def moderate_homebrew(entity_id, moderator_id, decision, comment=None):
    """Модерирует homebrew"""
    try:
        current_date = timezone.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Получаем текущий статус
        query0 = "SELECT status FROM homebrew_entities WHERE entity_id = %s"
        current_status = execute_sql_query(query0, [entity_id])[0]['status']
        
        # Вставляем запись о модерации
        query1 = """
            INSERT INTO homebrew_moderations 
            (moderator_id, entity_id, moderation_date, old_status, new_status)
            VALUES (%s, %s, %s, %s, %s)
        """
        execute_sql_query(query1, [moderator_id, entity_id, current_date, current_status, decision], fetch=False)
        
        # Обновляем статус homebrew
        query2 = """
            UPDATE homebrew_entities SET status = %s WHERE entity_id = %s
        """
        execute_sql_query(query2, [decision, entity_id], fetch=False)
        
        # Обновляем активность модератора
        query3 = """
            UPDATE users SET last_activity_date = %s WHERE user_id = %s
        """
        execute_sql_query(query3, [current_date, moderator_id], fetch=False)
        
        connection.commit()
        return True
    except Exception as e:
        connection.rollback()
        raise e
#use
class DashboardView(View):
    """Главная панель в зависимости от роли"""
    @method_decorator(login_required)
    def get(self, request):
        user_type = request.session.get('user_type')
        
        if user_type == 'admin':
            return redirect('admin_dashboard')
        elif user_type == 'moderator':
            return redirect('moderator_dashboard')
        else:
            return redirect('user_dashboard')

        
# ================== AJAX И ПАГИНАЦИЯ ==================

#use
def get_paginated_data(query,queryend, params=None, page=1, per_page=20):
    """Выполняет запрос с пагинацией"""
    try:
        # Сначала получаем общее количество записей
        count_query = f"SELECT COUNT(*) as total FROM ({query}) as subquery"
        count_result = execute_sql_query(count_query, params)
        total = count_result[0]['total'] if count_result else 0
        
        # Добавляем пагинацию к основному запросу
        offset = (page - 1) * per_page
        paginated_query = f"""
            {query}
            {queryend}
            OFFSET {offset} ROWS
            FETCH NEXT {per_page} ROWS ONLY
        """
        
        data = execute_sql_query(paginated_query, params)
        
        return {
            'data': data,
            'total': total,
            'page': page,
            'per_page': per_page,
            'pages': (total + per_page - 1) // per_page  # ceil division
        }
    except Exception as e:
        print(f"Pagination error: {e}")
        return {
            'data': [],
            'total': 0,
            'page': page,
            'per_page': per_page,
            'pages': 0
        }
#use
def get_user_statistics_paginated(page=1, per_page=20):
    """Получает статистику пользователей с пагинацией"""
    query = """
        SELECT user_id, system_id,
            COUNT(DISTINCT character_id) as character_count,
            COUNT(DISTINCT entity_id) as homebrew_count,
            MAX(last_activity_date) as last_activity
        FROM (
            SELECT u.user_id, c.system_id, c.character_id, NULL as entity_id, u.last_activity_date
            FROM users u
            LEFT JOIN characters c ON u.user_id = c.user_id
            INNER JOIN game_systems gs ON gs.system_id = c.system_id AND gs.is_active = 1
            UNION ALL 
            SELECT u.user_id, he.system_id, NULL as character_id, he.entity_id, u.last_activity_date
            FROM users u
            LEFT JOIN homebrew_entities he ON u.user_id = he.author_id
            INNER JOIN game_systems gs ON gs.system_id = he.system_id AND gs.is_active = 1
        ) as UserData
        GROUP BY user_id, system_id
    """
    queryend = "ORDER BY character_count DESC, homebrew_count DESC"

    return get_paginated_data(query, queryend, page=page, per_page=per_page)
#use
def get_session_statistics_paginated(page=1, per_page=20):
    """Получает статистику сессий с пагинацией"""
    query = """
        SELECT 
            u.user_id, 
            us.session_id, 
            us.login_date, 
            us.logout_date,
            DATEDIFF(SECOND, us.login_date, us.logout_date) as session_duration_seconds,
            DATEDIFF(MINUTE, us.login_date, us.logout_date) as session_duration_minutes,
            COUNT(DISTINCT c.character_id) as characters_edited,
            COUNT(DISTINCT ev.view_id) as entities_viewed,
            CASE 
                WHEN us.logout_date IS NULL THEN 'active'
                ELSE 'completed'
            END as session_status
        FROM user_sessions us
        JOIN users u ON us.user_id = u.user_id
        LEFT JOIN characters c ON u.user_id = c.user_id 
            AND c.last_modified_date BETWEEN us.login_date AND us.logout_date
        LEFT JOIN entity_views ev ON u.user_id = ev.user_id 
            AND ev.view_date BETWEEN us.login_date AND us.logout_date
        GROUP BY u.user_id, us.session_id, us.login_date, us.logout_date
    """
    queryend ="ORDER BY session_duration_seconds DESC"
    return get_paginated_data(query, queryend, page=page, per_page=per_page)

# ================== ФУНКЦИИ ДЛЯ ФИЛЬТРАЦИИ ==================
#use
def get_filtered_user_stats(filters=None, page=1, per_page=20):
    """Получает отфильтрованную статистику пользователей"""
    filters = filters or {}
    
    base_query = """
     SELECT user_id, system_id,
            COUNT(DISTINCT character_id) as character_count,
            COUNT(DISTINCT entity_id) as homebrew_count,
            MAX(last_activity_date) as last_activity
        FROM (
            SELECT u.user_id, c.system_id, c.character_id, NULL as entity_id, u.last_activity_date
            FROM users u
            LEFT JOIN characters c ON u.user_id = c.user_id
            INNER JOIN game_systems gs ON gs.system_id = c.system_id AND gs.is_active = 1
            UNION ALL 
            SELECT u.user_id, he.system_id, NULL as character_id, he.entity_id, u.last_activity_date
            FROM users u
            LEFT JOIN homebrew_entities he ON u.user_id = he.author_id
            INNER JOIN game_systems gs ON gs.system_id = he.system_id AND gs.is_active = 1
        ) as UserData
        WHERE 1=1


    """
    
    params = []
    
    # Добавляем фильтры
    if filters.get('system_id'):
        base_query += " AND system_id = %s"
        params.append(filters['system_id'])

     # Если нет HAVING, добавляем GROUP BY
    if 'HAVING' not in base_query:
        base_query += " GROUP BY user_id, system_id"
    
    if filters.get('min_characters'):
        base_query += " HAVING COUNT(DISTINCT character_id) >= %s"
        params.append(filters['min_characters'])
    
    #if filters.get('has_homebrew'):
     #   base_query += " HAVING COUNT(DISTINCT entity_id) > 0 "
    
    if 'HAVING' not in base_query and filters.get('has_homebrew'):
        base_query += " HAVING COUNT(DISTINCT entity_id) > 0" 
    else:
        if filters.get('has_homebrew'):
             base_query += " AND COUNT(DISTINCT entity_id) > 0" 
   

    queryend = "ORDER BY character_count DESC, homebrew_count DESC"
    return get_paginated_data(base_query, queryend, params, page=page, per_page=per_page)

def get_filtered_session_stats(filters=None, page=1, per_page=20):
    """Получает отфильтрованную статистику сессий"""
    filters = filters or {}
    
    base_query = """
        SELECT 
            u.user_id, 
            us.session_id, 
            us.login_date, 
            us.logout_date,
            DATEDIFF(SECOND, us.login_date, us.logout_date) as session_duration_seconds,
            DATEDIFF(MINUTE, us.login_date, us.logout_date) as session_duration_minutes,
            COUNT(DISTINCT c.character_id) as characters_edited,
            COUNT(DISTINCT ev.view_id) as entities_viewed,
            CASE 
                WHEN us.logout_date IS NULL THEN 'active'
                ELSE 'completed'
            END as session_status
        FROM user_sessions us
        JOIN users u ON us.user_id = u.user_id
        LEFT JOIN characters c ON u.user_id = c.user_id 
            AND c.last_modified_date BETWEEN us.login_date AND us.logout_date
        LEFT JOIN entity_views ev ON u.user_id = ev.user_id 
            AND ev.view_date BETWEEN us.login_date AND us.logout_date
        WHERE 1=1
    """
    
    params = []
    
    # Добавляем фильтры
    if filters.get('date_from'):
        base_query += " AND us.login_date >= %s"
        params.append(filters['date_from'])
    
    if filters.get('date_to'):
        base_query += " AND us.login_date <= %s"
        params.append(filters['date_to'])
    
    if filters.get('active_only'):
        base_query += " AND us.logout_date IS NULL"      

    
    base_query += " GROUP BY u.user_id, us.session_id, us.login_date, us.logout_date"
    queryend =" ORDER BY session_duration_seconds DESC"
    return get_paginated_data(base_query, queryend, params, page=page, per_page=per_page)