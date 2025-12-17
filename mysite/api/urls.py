from django.urls import path, include
from rest_framework.routers import DefaultRouter
#from .views import views
from .views.admin_views import AdminStatisticsViewSet, AdminUsersViewSet
from .views.moderator_views import ModeratorHomebrewViewSet
from .views.user_views import UserCharactersViewSet, UserHomebrewViewSet, UserNotificationsViewSet, UserRegistrationView

router = DefaultRouter()
# Админские маршруты
router.register(r'admin/statistics', AdminStatisticsViewSet, basename='admin-statistics')
router.register(r'admin/users', AdminUsersViewSet, basename='admin-users')

# Модераторские маршруты
router.register(r'moderator/homebrew', ModeratorHomebrewViewSet, basename='moderator-homebrew')

# Пользовательские маршруты
router.register(r'user/characters', UserCharactersViewSet, basename='user-characters')
router.register(r'user/homebrew', UserHomebrewViewSet, basename='user-homebrew')
router.register(r'user/notifications', UserNotificationsViewSet, basename='user-notifications')

# Публичные маршруты
urlpatterns = [
    path('register/', UserRegistrationView.as_view(), name='register'),
    path('', include(router.urls)),
]