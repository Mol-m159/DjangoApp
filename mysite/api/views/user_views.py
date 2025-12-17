from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db import transaction
from django.utils import timezone
import random
from ..models import *
from ..serializers import *
from ..permissions import IsUser, IsOwnerOrReadOnly

class UserCharactersViewSet(viewsets.ModelViewSet):
    permission_classes = [IsUser, IsOwnerOrReadOnly]
    serializer_class = CharactersSerializer
    
    def get_queryset(self):
        """Пользователь видит только своих персонажей"""
        return Characters.objects.filter(user_id=self.request.user_id)
    
    def perform_create(self, serializer):
        """Создание персонажа"""
        character = serializer.save(
            user_id=self.request.user_id,
            created_date=timezone.now(),
            last_modified_date=timezone.now()
        )
        
        CharacterEdits.objects.create(
            character_id=character.character_id,
            edit_date=timezone.now(),
            edit_type='creation'
        )
    
    @action(detail=True, methods=['put', 'patch'])
    def update_character(self, request, pk=None):
        """Обновление персонажа через API"""
        character = self.get_object()
        serializer = self.get_serializer(character, data=request.data, partial=True)
        
        if serializer.is_valid():
            system_id = request.data.get('system_id')
            if system_id is not None and system_id != '':
                serializer.save(
                    last_modified_date=timezone.now(), 
                    system_id=system_id
                )
                CharacterEdits.objects.create(
                character_id=character.character_id,
                edit_date=timezone.now(),
                edit_type='api_update'
            )           
            
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
    @action(detail=True, methods=['get'])
    def edit_history(self, request, pk=None):
        """История изменений персонажа (как в UserThread.editCharacterHistory)"""
        character = self.get_object()
        edits = CharacterEdits.objects.filter(
            character_id=character.character_id
        ).order_by('-edit_date')
        serializer = CharacterEditsSerializer(edits, many=True)
        return Response(serializer.data)

class UserHomebrewViewSet(viewsets.ModelViewSet):
    permission_classes = [IsUser, IsOwnerOrReadOnly]
    serializer_class = HomebrewEntitiesSerializer
    
    def get_queryset(self):
        """Пользователь видит только свой контент"""
        return HomebrewEntities.objects.filter(author_id=self.request.user_id)
    
    def perform_create(self, serializer):
        """Создание homebrew (как в UserThread.creation_Homebrew)"""
        ENTITY_TYPES = ["spell", "item", "class", "race", "ability"]
        
        entity_type = random.choice(ENTITY_TYPES)
        
        entity = serializer.save(
            author_id=self.request.user_id,
            entity_type=entity_type,
            created_date=timezone.now(),
            status='draft'
        )
        
        # Создаем первую версию
        HomebrewEdits.objects.create(
            entity_id=entity.entity_id,
            edit_date=timezone.now(),
            version_number=1
        )
    
    @action(detail=True, methods=['put', 'patch', 'post'])
    def update_homebrew(self, request, pk=None):
        """Обновление homebrew через API с увеличением версии"""
        entity = self.get_object()
        
        old_entity_type = entity.entity_type
        old_system_id = entity.system_id
        
        serializer = self.get_serializer(entity, data=request.data, partial=True)
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            with transaction.atomic():  
                updated_entity = serializer.save()
                entity_changed = False
                if 'entity_type' in request.data and request.data['entity_type'] != old_entity_type:
                    entity_changed = True
                if 'system_id' in request.data and request.data['system_id'] != old_system_id:
                    entity_changed = True
                
                new_status = request.data.get('status')
                old_status = entity.status
                
                if entity_changed or (new_status == 'moderation' and old_status != 'moderation'):
                    last_version = HomebrewEdits.objects.filter(
                        entity_id=entity.entity_id
                    ).order_by('-version_number').first()
                    
                    new_version = (last_version.version_number + 1) if last_version else 1
                    
                    HomebrewEdits.objects.create(
                        entity_id=entity.entity_id,
                        edit_date=timezone.now(),
                        version_number=new_version
                    )
                
                return Response(serializer.data)
        except Exception as e:
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
    @action(detail=True, methods=['post'])
    def submit_for_moderation(self, request, pk=None):
        """Отправка на модерацию """
        
        request.data['status'] = 'moderation'
        return self.update_homebrew(request, pk)
    
    @action(detail=True, methods=['get'])
    def view_count(self, request, pk=None):
        """Количество просмотров (как в UserThread.viewHomebrewCount)"""
        entity = self.get_object()
        count = EntityViews.objects.filter(entity_id=entity.entity_id).count()
        
        return Response({
            'entity_id': entity.entity_id,
            'view_count': count
        })

class UserNotificationsViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsUser]
    serializer_class = NotificationsSerializer
    
    def get_queryset(self):
        """Пользователь видит только свои уведомления"""
        return Notifications.objects.filter(user_id=self.request.user_id)

class UserRegistrationView(APIView):
    permission_classes = []  # Доступно всем
    
    def post(self, request):
        """Регистрация пользователя (как в UserThread.registration)"""
        registration_date = timezone.now()
        
        user = Users.objects.create(
            registration_date=registration_date,
            last_activity_date=registration_date
        )
        
        return Response({
            'user_id': user.user_id,
            'registration_date': user.registration_date
        }, status=status.HTTP_201_CREATED)