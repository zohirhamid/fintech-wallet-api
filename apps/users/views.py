from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import authenticate
from rest_framework_simplejwt.tokens import RefreshToken
from .serializers import RegisterSerializer, LoginSerializer
import requests
from django.conf import settings
from apps.users.models import User

class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    

class LoginView(generics.GenericAPIView):
    serializer_class = LoginSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        email = serializer.validated_data['email']
        password = serializer.validated_data['password']

        user = authenticate(request, email=email, password=password)

        if user:
            token = RefreshToken.for_user(user)
            return Response({'token': str(token.access_token)})
        
        return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)


class UserProfileView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        user = request.user
        return Response({
            "id": user.id,
            "email": user.email,
        })

class GoogleCallbackView(APIView):
    def get(self, request):
        error = request.query_params.get('error')
        if error:
            return Response({'error': error}, status=status.HTTP_400_BAD_REQUEST)
        
        code = request.query_params.get('code')
        if not code:
            return Response({'error': 'No code provided'}, status=status.HTTP_400_BAD_REQUEST)
        
        response = requests.post(
            'https://oauth2.googleapis.com/token',
            data = {
                'code': code,
                'client_id': settings.GOOGLE_CLIENT_ID,
                'client_secret': settings.GOOGLE_CLIENT_SECRET,
                'redirect_uri': 'http://127.0.0.1:8000/api/v1/auth/google/callback/',
                'grant_type': 'authorization_code'
            }
        )
        token_data = response.json()
        access_token = token_data.get('access_token')
        if not access_token:
            return Response({'error': 'Failed to get access token'}, status=status.HTTP_400_BAD_REQUEST)
        
        response = requests.get(
            'https://www.googleapis.com/oauth2/v2/userinfo',
            headers={
                'Authorization': f'Bearer {access_token}'
            }
        )
        user_info = response.json()
        email = user_info.get('email')
        if not email:
            return Response({'error': 'Failed to get user email'}, status=status.HTTP_400_BAD_REQUEST)
        
        name = user_info.get('name')
        
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                'full_legal_name': name
            }
        )

        token = RefreshToken.for_user(user)
        return Response({'token': str(token.access_token)})

class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data.get('refresh')
            if refresh_token:
                token = RefreshToken(refresh_token)
                token.blacklist()  # Requires 'rest_framework_simplejwt.token_blacklist' in INSTALLED_APPS
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception:
            return Response(status=status.HTTP_400_BAD_REQUEST)