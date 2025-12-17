from django.shortcuts import render, redirect
from django.contrib import messages
from django.views import View
from ..decorators import role_required
from django.utils.decorators import method_decorator
from .. import view

class ModeratorDashboardView(View):
    """Панель модератора"""
    @method_decorator(role_required(['moderator', 'admin']))
    def get(self, request):
        try:
            moderation_queue = view.get_moderation_queue()
            queue_count = len(moderation_queue)
        except Exception as e:
            moderation_queue = []
            queue_count = 0
            print(f"Error fetching moderation queue: {e}")
        
        context = {
            'moderation_queue': moderation_queue[:5],  # Первые 5 записей
            'queue_count': queue_count,
            'user_id': request.session.get('user_id'),
            'user_type': request.session.get('user_type'),
            'user_name': request.session.get('user_name'),
        }
        return render(request, 'moderator/dashboard.html', context)

class ModerationQueueView(View):
    """Полная очередь модерации"""
    @method_decorator(role_required(['moderator', 'admin']))
    def get(self, request):
        try:
            queue = view.get_moderation_queue()
            
            # Считаем приоритеты
            high_priority = len([q for q in queue if q.get('days_in_queue', 0) >= 2])
            medium_priority = len([q for q in queue if q.get('days_in_queue', 0) == 1])
            low_priority = len([q for q in queue if q.get('days_in_queue', 0) == 0])
            
        except Exception as e:
            queue = []
            high_priority = medium_priority = low_priority = 0
            print(f"Error fetching full queue: {e}")
        
        context = {
            'queue': queue,
            'high_priority_count': high_priority,
            'medium_priority_count': medium_priority,
            'low_priority_count': low_priority,
            'user_id': request.session.get('user_id'),
            'user_type': request.session.get('user_type'),
            'user_name': request.session.get('user_name'),
        }
        return render(request, 'moderator/moderation_queue.html', context)

class ModerateItemView(View):
    """Страница модерации конкретного элемента"""
    @method_decorator(role_required(['moderator', 'admin']))
    def get(self, request, entity_id):
        try:
            item = view.get_homebrew_by_id(entity_id)
            if not item:
                messages.error(request, f'Элемент #{entity_id} не найден')
                return redirect('moderation_queue')
            
            # Получаем историю изменений
            edit_history = view.get_homebrew_edits(entity_id)
            
        except Exception as e:
            item = None
            edit_history = []
            messages.error(request, f'Ошибка загрузки элемента: {str(e)}')
            return redirect('moderation_queue')
        
        context = {
            'item': item,
            'edit_history': edit_history,
            'user_id': request.session.get('user_id'),
            'user_type': request.session.get('user_type'),
            'user_name': request.session.get('user_name'),
        }
        return render(request, 'moderator/moderate_item.html', context)
    
    @method_decorator(role_required(['moderator', 'admin']))
    def post(self, request, entity_id):
        decision = request.POST.get('decision')
        comment = request.POST.get('comment', '')
        moderator_id = request.session.get('user_id')
        
        if decision in ['approved', 'rejected']:
            try:
                view.moderate_homebrew(entity_id, moderator_id, decision)
                messages.success(request, f'Элемент {entity_id} успешно {decision}')
            except Exception as e:
                messages.error(request, f'Ошибка при модерации: {str(e)}')
        else:
            messages.error(request, 'Необходимо выбрать решение')
        
        return redirect('moderation_queue')
