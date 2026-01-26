from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.validators import MinValueValidator
from decimal import Decimal
from django.db.models import Q

class UserManager(BaseUserManager):
    """
    Custom manager for User model with email as the unique identifier.
    Handles user creation with proper password hashing and field validation.
    """
    def create_user(self, email, full_legal_name, password=None, **extra_fields):
        if not email:
            raise ValueError('Email is required')
        if not full_legal_name:
            raise ValueError('Full legal name is required')
        
        user = self.model(
            email=self.normalize_email(email),
            full_legal_name=full_legal_name,
            **extra_fields
        )
        user.set_password(password)
        user.save(using=self._db)
        return user
    
    def create_superuser(self, email, full_legal_name, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('verification_status', User.VerificationStatus.VERIFIED)
        return self.create_user(email, full_legal_name, password, **extra_fields)

class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)

    full_legal_name = models.CharField(max_length=255)
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True)
    id_document_number = models.CharField(max_length=100, blank=True)

    class VerificationStatus(models.TextChoices):
        PENDING = 'pending', 'Pending'
        VERIFIED = 'verified', 'Verified'
        REJECTED = 'rejected', 'Rejected'

    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING
    )

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_legal_name']

    def __str__(self) -> str:
        return f"{self.full_legal_name}"