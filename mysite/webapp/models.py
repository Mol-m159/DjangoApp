from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone

class UserSession(models.Model):
    """Хранение сессий пользователей для веб-интерфейса"""
    user_id = models.IntegerField()
    user_type = models.CharField(max_length=20, choices=[
        ('admin', 'Administrator'),
        ('moderator', 'Moderator'),
        ('user', 'Regular User')
    ])
    session_key = models.CharField(max_length=40, unique=True)  # Убрали null=True
    login_time = models.DateTimeField(auto_now_add=True)
    last_activity = models.DateTimeField(auto_now=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    class Meta:
        db_table = 'web_user_sessions'
    
    def __str__(self):
        return f"{self.user_type} #{self.user_id}"
    
    @classmethod
    def create_or_update(cls, user_id, user_type, session_key, ip_address=None):
        """Создать или обновить сессию пользователя"""
        session, created = cls.objects.update_or_create(
            session_key=session_key,
            defaults={
                'user_id': user_id,
                'user_type': user_type,
                'ip_address': ip_address,
                'last_activity': timezone.now()
            }
        )
        return session, created