from rest_framework import serializers
from .models import *

class UsersSerializer(serializers.ModelSerializer):
    class Meta:
        model = Users
        fields = '__all__'

class GameSystemsSerializer(serializers.ModelSerializer):
    class Meta:
        model = GameSystems
        fields = '__all__'

class CharactersSerializer(serializers.ModelSerializer):
    class Meta:
        model = Characters
        fields = '__all__'

class CharacterEditsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CharacterEdits
        fields = '__all__'

class HomebrewEntitiesSerializer(serializers.ModelSerializer):
    class Meta:
        model = HomebrewEntities
        fields = '__all__'

class HomebrewEditsSerializer(serializers.ModelSerializer):
    class Meta:
        model = HomebrewEdits
        fields = '__all__'

class HomebrewModerationsSerializer(serializers.ModelSerializer):
    class Meta:
        model = HomebrewModerations
        fields = '__all__'

class EntityViewsSerializer(serializers.ModelSerializer):
    class Meta:
        model = EntityViews
        fields = '__all__'

class NotificationsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notifications
        fields = '__all__'

class NotificationEventsSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationEvents
        fields = '__all__'

class UserSessionsSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserSessions
        fields = '__all__'

class SystemEventsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SystemEvents
        fields = '__all__'