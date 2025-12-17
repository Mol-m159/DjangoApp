import requests
import json
from django.shortcuts import render, redirect
from django.contrib import messages
from django.views import View
from django.conf import settings
from django.utils import timezone
from django.db import connection
from django.http import JsonResponse
from ..decorators import role_required, login_required
from django.utils.decorators import method_decorator
from ..models import UserSession
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from .. import view

class UserDashboardView(View):
    """Панель пользователя"""
    @method_decorator(role_required(['user', 'moderator', 'admin']))
    def get(self, request):
        user_id = request.session.get('user_id')
        
        try:
            # Получаем персонажей пользователя
            characters = view.get_user_characters(user_id)
            
            # Получаем homebrew пользователя
            homebrew_items = view.get_user_homebrew(user_id)
            
            # Обновляем активность пользователя
            current_date = timezone.now().strftime('%Y-%m-%d %H:%M:%S')
            query = """
                UPDATE users SET last_activity_date = %s WHERE user_id = %s
            """
            view.execute_sql_query(query, [current_date, user_id], fetch=False)
            
        except Exception as e:
            characters = []
            homebrew_items = []
            print(f"Error fetching user data: {e}")
        
        context = {
            'characters': characters[:5],  # Последние 5 персонажей
            'homebrew_items': homebrew_items[:5],  # Последние 5 homebrew
            'character_count': len(characters),
            'homebrew_count': len(homebrew_items),
            'user_id': user_id,
            'user_type': request.session.get('user_type'),
            'user_name': request.session.get('user_name'),
        }
        return render(request, 'user/dashboard.html', context)
    
    
# =============== ПЕРСОНАЖИ ===============

class CharacterListView(View):
    """Список персонажей пользователя"""
    @method_decorator(role_required(['user', 'moderator', 'admin']))
    def get(self, request):
        user_id = request.session.get('user_id')
        
        try:
            characters = view.get_user_characters(user_id)
        except Exception as e:
            characters = []
            print(f"Error fetching characters: {e}")
        
        context = {
            'characters': characters,
            'user_id': user_id,
            'user_type': request.session.get('user_type'),
            'user_name': request.session.get('user_name'),
        }
        return render(request, 'user/characters/list.html', context)

class CharacterDetailView(View):
    """Детальная информация о персонаже"""
    @method_decorator(role_required(['user', 'moderator', 'admin']))
    def get(self, request, character_id):
        user_id = request.session.get('user_id')
        
        try:
            # Получаем информацию о персонаже
            query = """
                SELECT character_id, user_id, system_id, created_date, last_modified_date
                FROM characters 
                WHERE character_id = %s AND user_id = %s
            """
            characters = view.execute_sql_query(query, [character_id, user_id])
            
            if not characters:
                messages.error(request, 'Персонаж не найден или у вас нет к нему доступа')
                return redirect('character_list')
            
            character = characters[0]
            
            # Получаем историю изменений
            edit_history = view.get_character_edits(character_id)
            
        except Exception as e:
            messages.error(request, f'Ошибка загрузки данных: {str(e)}')
            return redirect('character_list')
        
        context = {
            'character': character,
            'edit_history': edit_history,
            'user_id': user_id,
            'user_type': request.session.get('user_type'),
            'user_name': request.session.get('user_name'),
        }
        return render(request, 'user/characters/detail.html', context)

# =============== HOMEBREW ===============

class HomebrewListView(View):
    """Список homebrew пользователя"""
    @method_decorator(role_required(['user', 'moderator', 'admin']))
    def get(self, request):
        user_id = request.session.get('user_id')
        
        try:
            homebrew_items = view.get_user_homebrew(user_id)
            
            # Добавляем количество просмотров
            for item in homebrew_items:
                query = """
                    SELECT COUNT(*) as count 
                    FROM entity_views 
                    WHERE entity_id = %s
                """
                view_count = view.execute_sql_query(query, [item['entity_id']])
                item['view_count'] = view_count[0]['count'] if view_count else 0
                
                # Добавляем количество версий
                version_query = """
                    SELECT COUNT(*) as count 
                    FROM homebrew_edits 
                    WHERE entity_id = %s
                """
                version_count = view.execute_sql_query(version_query, [item['entity_id']])
                item['version_count'] = version_count[0]['count'] if version_count else 1
            
            # Подсчет по статусам
            status_counts = {
                'approved': len([h for h in homebrew_items if h['status'] == 'approved']),
                'moderation': len([h for h in homebrew_items if h['status'] == 'moderation']),
                'rejected': len([h for h in homebrew_items if h['status'] == 'rejected']),
                'draft': len([h for h in homebrew_items if h['status'] == 'draft']),
            }
            
        except Exception as e:
            homebrew_items = []
            status_counts = {'approved': 0, 'moderation': 0, 'rejected': 0, 'draft': 0}
            print(f"Error fetching homebrew: {e}")
        
        context = {
            'homebrew_items': homebrew_items,
            'total_count': len(homebrew_items),
            'approved_count': status_counts['approved'],
            'moderation_count': status_counts['moderation'],
            'rejected_count': status_counts['rejected'],
            'draft_count': status_counts['draft'],
            'user_id': user_id,
            'user_type': request.session.get('user_type'),
            'user_name': request.session.get('user_name'),
        }
        return render(request, 'user/homebrew/list.html', context)


class HomebrewDetailView(View):
    """Детальная информация о homebrew"""
    @method_decorator(role_required(['user', 'moderator', 'admin']))
    def get(self, request, entity_id):
        user_id = request.session.get('user_id')
        
        try:
            # Получаем информацию о homebrew
            homebrew = view.get_homebrew_by_id(entity_id)
            
            if not homebrew:
                messages.error(request, 'Контент не найден')
                return redirect('homebrew_list')
            
            # Проверяем, что пользователь имеет доступ (является автором или модератором/админом)
            user_type = request.session.get('user_type')
            if homebrew['author_id'] != user_id and user_type not in ['moderator', 'admin']:
                messages.error(request, 'У вас нет доступа к этому контенту')
                return redirect('homebrew_list')
            
            # Получаем историю изменений
            edit_history = view.get_homebrew_edits(entity_id)
            
            # Получаем историю модерации
            moderation_history = view.get_homebrew_moderation_history(entity_id)
            
            # Добавляем цвет статуса для отображения
            status_colors = {
                'approved': 'success',
                'moderation': 'warning',
                'rejected': 'danger',
                'draft': 'secondary'
            }
            homebrew['status_color'] = status_colors.get(homebrew['status'], 'light')
            
        except Exception as e:
            messages.error(request, f'Ошибка загрузки данных: {str(e)}')
            return redirect('homebrew_list')
        
        context = {
            'homebrew': homebrew,
            'edit_history': edit_history,
            'moderation_history': moderation_history,
            'user_id': user_id,
            'user_type': request.session.get('user_type'),
            'user_name': request.session.get('user_name'),
        }
        return render(request, 'user/homebrew/detail.html', context)

# =============== УВЕДОМЛЕНИЯ ===============

class NotificationsView(View):
    """Список уведомлений"""
    @method_decorator(role_required(['user', 'moderator', 'admin']))
    def get(self, request):
        user_id = request.session.get('user_id')
        
        try:
            notifications = view.get_user_notifications(user_id)
            
            # Форматируем данные для отображения
            for notification in notifications:
                # Определяем тип сообщения
                if notification['notification_type'] == 'homebrew_approved':
                    notification['message'] = 'Ваш контент был одобрен'
                elif notification['notification_type'] == 'homebrew_rejected':
                    notification['message'] = 'Ваш контент был отклонен'
                elif notification['notification_type'] == 'welcome_message':
                    notification['message'] = 'Добро пожаловать в систему!'
                else:
                    notification['message'] = 'У вас новое уведомление'
            
            # Подсчет по типам
            total_count = len(notifications)
            
        except Exception as e:
            notifications = []
            total_count = 0
            print(f"Error fetching notifications: {e}")
        
        context = {
            'notifications': notifications,
            'total_count': total_count,
            'user_id': user_id,
            'user_type': request.session.get('user_type'),
            'user_name': request.session.get('user_name'),
        }
        return render(request, 'user/notifications.html', context)