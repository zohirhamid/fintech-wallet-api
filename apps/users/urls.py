# apps/users/urls.py
from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import RegisterView, LoginView, UserProfileView

urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('me/', UserProfileView.as_view(), name="user_profile"),

    #path('logout', LogoutView.as_view()),
    #path('refresh', RefreshView.as_view()),
    #path('verify-email', VerifyEmailView.as_view()),
    #path('resend-verification', ResendVerificationView.as_view()),
    #path('google', GoogleAuthView.as_view()),
    #path('google/callback', GoogleCallbackView.as_view()),
    #path('me/kyc', KYCView.as_view()),
]
