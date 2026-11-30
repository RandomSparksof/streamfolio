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
    path("health/", views.health, name="health"),
    path("privacy/", views.privacy, name="privacy"),
    path("account/delete/", views.account_delete, name="account-delete"),
    path("dashboard/feedback/", views.beta_feedback, name="beta-feedback"),
    path("password/reset/", views.BetaPasswordResetView.as_view(
        template_name="core/password_reset.html",
        email_template_name="core/password_reset_email.txt",
        subject_template_name="core/password_reset_subject.txt",
        extra_context={"heading": "Reset your password"},
    ), name="password_reset"),
    path("password/reset/sent/", auth.PasswordResetDoneView.as_view(
        template_name="core/password_reset.html",
        extra_context={"heading": "Check your email", "message": "If your account can receive a reset link, it will arrive shortly."},
    ), name="password_reset_done"),
    path("password/reset/<uidb64>/<token>/", auth.PasswordResetConfirmView.as_view(
        template_name="core/password_reset.html",
        extra_context={"heading": "Choose a new password"},
    ), name="password_reset_confirm"),
    path("password/reset/complete/", auth.PasswordResetCompleteView.as_view(
        template_name="core/password_reset.html",
        extra_context={"heading": "Password changed", "message": "You can sign in with your new password."},
    ), name="password_reset_complete"),
    path("signup/", views.signup, name="signup"),
    path("login/", auth.LoginView.as_view(template_name="core/auth.html", extra_context={"heading": "Sign in"}), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("dashboard/", views.overview, name="overview"),
    path("dashboard/services/", views.streaming_services, name="streaming-services"),
    path("dashboard/calendar/", views.calendar, name="release-calendar"),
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
