from rest_framework import permissions

class IsAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        # Предполагаем, что роль передается в headers или JWT токене
        # В реальном приложении это может быть из JWT или сессии
        return request.user_type == 'admin'

class IsModerator(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user_type in ['admin', 'moderator']

class IsUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user_type in ['admin', 'moderator', 'user']

class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    Разрешение, позволяющее редактировать объект только его владельцу.
    """
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        
        # Проверяем, является ли пользователь владельцем
        if hasattr(obj, 'user_id'):
            return obj.user_id == request.user_id
        elif hasattr(obj, 'author_id'):
            return obj.author_id == request.user_id
        return False