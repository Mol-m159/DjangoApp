from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Count, Q, F
from ..models import *
from ..serializers import *
from ..permissions import IsAdmin

class AdminStatisticsViewSet(viewsets.ViewSet):
    permission_classes = [IsAdmin]
    
    def list(self, request):
        """Системная статистика (как в AdminThread.systemStatistic)"""
        # Статистика по системам
        system_stats = GameSystems.objects.annotate(
            character_count=Count('characters', distinct=True)
        ).values('system_id', 'character_count')
        
        # Полная статистика систем
        full_system_stats = GameSystems.objects.filter(
            is_active=True
        ).annotate(
            total_views=Count('homebrew_entities__entity_views', distinct=True),
            homebrew_count=Count('homebrew_entities', distinct=True),
            character_count=Count('characters', distinct=True),
            active_users=Count('characters__user', distinct=True)
        ).values(
            'system_id', 'created_date', 'is_active',
            'total_views', 'homebrew_count', 'character_count', 'active_users'
        ).order_by('-total_views', '-homebrew_count')
        
        return Response({
            'system_stats': list(system_stats),
            'full_system_stats': list(full_system_stats)
        })
    
    @action(detail=False, methods=['get'])
    def user_statistics(self, request):
        """Статистика пользователей (как в AdminThread.userStatistic)"""
        from django.db import connection
        
        # Можно использовать raw SQL или ORM
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT u.user_id, gs.system_id, COUNT(DISTINCT c.character_id) as character_count,
                    COUNT(DISTINCT he.entity_id) as homebrew_count, MAX(u.last_activity_date) as last_activity
                FROM users u
                LEFT JOIN characters c ON u.user_id = c.user_id
                LEFT JOIN homebrew_entities he ON u.user_id = he.author_id
                LEFT JOIN game_systems gs ON c.system_id = gs.system_id OR he.system_id = gs.system_id
                WHERE gs.is_active = 1
                GROUP BY u.user_id, gs.system_id
                ORDER BY character_count DESC, homebrew_count DESC;
            """)
            columns = [col[0] for col in cursor.description]
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        return Response(results)
    
    @action(detail=False, methods=['get'])
    def session_statistics(self, request):
        """Статистика сессий (как в AdminThread.sessionStatistic)"""
        from django.db import connection
        
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT u.user_id, us.session_id, us.login_date, us.logout_date,
                    DATEDIFF(SECOND, us.login_date, us.logout_date) as session_duration_seconds,
                    DATEDIFF(MINUTE, us.login_date, us.logout_date) as session_duration_minutes,
                    COUNT(DISTINCT c.character_id) as characters_edited,
                    COUNT(DISTINCT ev.view_id) as entities_viewed
                FROM user_sessions us
                JOIN users u ON us.user_id = u.user_id
                LEFT JOIN characters c ON u.user_id = c.user_id 
                    AND c.last_modified_date BETWEEN us.login_date AND us.logout_date
                LEFT JOIN entity_views ev ON u.user_id = ev.user_id 
                    AND ev.view_date BETWEEN us.login_date AND us.logout_date
                GROUP BY u.user_id, us.session_id, us.login_date, us.logout_date
                ORDER BY session_duration_seconds DESC;
            """)
            columns = [col[0] for col in cursor.description]
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        return Response(results)
    
    @action(detail=False, methods=['get'])
    def moderation_history(self, request):
        """История модерации (как в AdminThread.viewHistory)"""
        from django.db import connection
        
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    he.entity_id, he.entity_type, he.created_date as entity_created, 
                    u.user_id as author_id, u.registration_date as author_registered,
                    gs.system_id, gs.created_date as system_created, he.status, 
                    COUNT(he_edits.edit_id) as edit_count,
                    MAX(he_edits.edit_date) as last_edit_date, 
                    MAX(he_edits.version_number) as current_version,
                    COUNT(hm.moderation_id) as moderation_count, 
                    MAX(hm.moderation_date) as last_moderation_date,
                    MAX(CASE WHEN hm.new_status = 'approved' THEN hm.moderation_date END) as last_approval_date,
                    MAX(CASE WHEN hm.new_status = 'rejected' THEN hm.moderation_date END) as last_rejection_date
                FROM homebrew_entities he
                JOIN users u ON he.author_id = u.user_id
                JOIN game_systems gs ON he.system_id = gs.system_id
                LEFT JOIN homebrew_edits he_edits ON he.entity_id = he_edits.entity_id
                LEFT JOIN homebrew_moderations hm ON he.entity_id = hm.entity_id
                WHERE he.status = 'moderation'
                GROUP BY he.entity_id, he.entity_type, he.created_date, u.user_id, 
                         u.registration_date, gs.system_id, gs.created_date, he.status
                ORDER BY 
                    DATEDIFF(DAY, u.registration_date, GETDATE()) ASC,
                    he.created_date ASC;
            """)
            columns = [col[0] for col in cursor.description]
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        return Response(results)

class AdminUsersViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdmin]
    queryset = Users.objects.all()
    serializer_class = UsersSerializer
    
    @action(detail=True, methods=['post'])
    def block_user(self, request, pk=None):
        """Блокировка пользователя (дополнительный функционал)"""
        user = self.get_object()
        # Логика блокировки пользователя
        return Response({'status': f'User {pk} blocked'})