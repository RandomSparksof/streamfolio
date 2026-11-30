from django.contrib.auth import views as auth
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import views

router = DefaultRouter()
router.register("users", views.UserViewSet, basename="user")
router.register("watch-history", views.WatchHistoryViewSet, basename="watchhistory")

urlpatterns = [
    path("", views.home, name="home"),
    path("signup/", views.signup, name="signup"),
    path("login/", auth.LoginView.as_view(template_name="core/auth.html", extra_context={"heading": "Sign in"}), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("dashboard/", views.overview, name="overview"),
    path("dashboard/discover/", views.discover, name="discover"),
    path("dashboard/history/", views.history, name="history"),
    path("dashboard/history/add/", views.watch_edit, name="watch-add"),
    path("dashboard/history/<int:pk>/", views.watch_edit, name="watch-edit"),
    path("dashboard/history/<int:pk>/delete/", views.watch_delete, name="watch-delete"),
    path("dashboard/subscriptions/", views.subscriptions, name="subscriptions"),
    path("dashboard/subscriptions/add/", views.subscription_edit, name="subscription-add"),
    path("dashboard/subscriptions/<int:pk>/", views.subscription_edit, name="subscription-edit"),
    path("dashboard/subscriptions/<int:pk>/delete/", views.subscription_delete, name="subscription-delete"),
    path("dashboard/settings/", views.settings, name="settings"),
    path("api/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/", include(router.urls)),
]
