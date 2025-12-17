from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.utils import timezone
from ..models import *
from ..serializers import *
from ..permissions import IsModerator, IsOwnerOrReadOnly
import random

class ModeratorHomebrewViewSet(viewsets.ModelViewSet):
    permission_classes = [IsModerator]
    serializer_class = HomebrewEntitiesSerializer
    
    def get_queryset(self):
        """Модератор видит только записи на модерации"""
        return HomebrewEntities.objects.filter(status='moderation')
    
    @action(detail=True, methods=['post'])
    def moderate(self, request, pk=None):
        """Модерация записи (как в ModeratorThread.moderation)"""
        STATUSES = ["approved", "rejected"]
        
        entity = self.get_object()
        decision = random.choice(STATUSES)  # В реальном приложении решение из request
        
        # Создаем запись о модерации
        moderation = HomebrewModerations.objects.create(
            moderator_id=request.user_id,
            entity_id=entity.entity_id,
            moderation_date=timezone.now(),
            old_status=entity.status,
            new_status=decision
        )
        
        # Обновляем статус сущности
        entity.status = decision
        entity.save()
        
        return Response({
            'status': 'moderated',
            'entity_id': entity.entity_id,
            'decision': decision,
            'moderation_id': moderation.moderation_id
        })
    
    @action(detail=False, methods=['get'])
    def moderation_queue(self, request):
        """Очередь на модерацию"""
        entities = self.get_queryset().order_by('created_date')[:100]
        serializer = self.get_serializer(entities, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def moderation_history(self, request):
        """История модераций модератора"""
        moderations = HomebrewModerations.objects.filter(
            moderator_id=request.user_id
        ).order_by('-moderation_date')
        serializer = HomebrewModerationsSerializer(moderations, many=True)
        return Response(serializer.data)