from django.urls import path
from . import view
from .views import admin
from .views import login
from .views import moder
from .views import user

urlpatterns = [
    # ================== АУТЕНТИФИКАЦИЯ ==================
    path('login/', login.LoginView.as_view(), name='login'),
    path('logout/', login.LogoutView.as_view(), name='logout'),
    
    # ================== ГЛАВНЫЕ МАРШРУТЫ ==================
    path('', view.DashboardView.as_view(), name='dashboard'),
    
    # ================== АДМИНСКИЕ МАРШРУТЫ ==================
    path('admin/', admin.AdminDashboardView.as_view(), name='admin_dashboard'),
    path('admin/user-stats/', admin.AdminUserStatsView.as_view(), name='admin_user_stats'),
    path('admin/session-stats/', admin.AdminSessionStatsView.as_view(), name='admin_session_stats'),

    
    # ================== МОДЕРАТОРСКИЕ МАРШРУТЫ ==================
    path('moderator/', moder.ModeratorDashboardView.as_view(), name='moderator_dashboard'),
    path('moderator/queue/', moder.ModerationQueueView.as_view(), name='moderation_queue'),
    path('moderator/moderate/<int:entity_id>/', moder.ModerateItemView.as_view(), name='moderate_item'),
    
    # ================== ПОЛЬЗОВАТЕЛЬСКИЕ МАРШРУТЫ ==================
    path('user/', user.UserDashboardView.as_view(), name='user_dashboard'),
    
    # Персонажи
    path('user/characters/', user.CharacterListView.as_view(), name='character_list'),
    path('user/characters/<int:character_id>/', user.CharacterDetailView.as_view(), name='character_detail'),
    
    # Homebrew контент
    path('user/homebrew/', user.HomebrewListView.as_view(), name='homebrew_list'),
    path('user/homebrew/<int:entity_id>/', user.HomebrewDetailView.as_view(), name='homebrew_detail'),
    
    # Уведомления
    path('user/notifications/', user.NotificationsView.as_view(), name='notifications')
    
]