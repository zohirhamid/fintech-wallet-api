from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.validators import MinValueValidator
from decimal import Decimal
from django.db.models import Q
from django.core.exceptions import ValidationError


class UserManager(BaseUserManager):
    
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

class Wallet(models.Model):
    class Currency(models.TextChoices):
        USD = 'USD', 'US Dollar'
        EUR = 'EUR', 'Euro'
        GBP = 'GBP', 'British Pound'
    
    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        FROZEN = 'frozen', 'Frozen'

    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wallets')
    currency = models.CharField(max_length=3, choices=Currency.choices)
    balance = models.DecimalField(max_digits=19, decimal_places=2, default=Decimal('0.00'), validators=[MinValueValidator(Decimal('0.00'))])
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(balance__gte=Decimal('0.00')),
                name='balance_non_negative'
            ),
        ]

    def __str__(self):
        return f"{self.owner.email} - {self.currency} ({self.balance})"

class Transaction(models.Model):
    class Type(models.TextChoices):
        DEPOSIT = 'deposit', 'Deposit'
        WITHDRAWAL = 'withdrawal', 'Withdrawal'
        TRANSFER = 'transfer', 'Transfer'
    
    class Status(models.TextChoices):
        SUCCESS = 'success', 'Success'
        FAILED = 'failed', 'Failed'
        PENDING = 'pending', 'Pending'

    # Unique request identifier to prevent duplicate processing
    idempotency_key = models.CharField(max_length=255, unique=True)

    type = models.CharField(max_length=20, choices=Type.choices)
    amount = models.DecimalField(max_digits=19, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    source_wallet = models.ForeignKey(
        Wallet,
        on_delete=models.PROTECT,
        related_name='outgoing_transactions',
        null=True,
        blank=True
    )
    destination_wallet = models.ForeignKey(
        Wallet,
        on_delete=models.PROTECT,
        related_name='incoming_transactions',
        null=True,
        blank=True
    )

    class Meta:
        constraints = [
            # Deposit: must have destination, no source
            models.CheckConstraint(
                condition=~Q(type='deposit') | (
                    Q(source_wallet__isnull=True) & Q(destination_wallet__isnull=False)
                ),
                name='deposit_has_destination_only'
            ),

            # Withdrawal: must have source, no destination
            models.CheckConstraint(
                condition=~Q(type='withdrawal') | (
                    Q(source_wallet__isnull=False) & Q(destination_wallet__isnull=True)
                ),
                name='withdrawal_has_source_only'
            ),

            # Transfer: must have both
            models.CheckConstraint(
                condition=~Q(type='transfer') | (
                    Q(source_wallet__isnull=False) & Q(destination_wallet__isnull=False)
                ),
                name='transfer_has_both_wallets'
            ),

            # prevent self-transfers
            models.CheckConstraint(
                condition=~Q(source_wallet=models.F('destination_wallet')) | Q(source_wallet__isnull=True),
                name='no_self_transfer'
            ),
        ]

    def clean(self):
        super().clean()

        if self.type == self.Type.DEPOSIT:
            if self.source_wallet is not None:
                raise ValidationError({'source_wallet': "Deposits cannot have a source wallet."})
            if self.destination_wallet is None:
                raise ValidationError({'destination_wallet': "Deposits must have a destination wallet."})
            
        elif self.type == self.Type.WITHDRAWAL:
            if self.destination_wallet is not None:
                raise ValidationError({'destination_wallet': "Withdrawals cannot have a destination wallet."})
            if self.source_wallet is None:
                raise ValidationError({'source_wallet': "Withdrawals must have a source wallet."})
        
        elif self.type == self.Type.TRANSFER:
            errors = {}
            if self.source_wallet is None:
                errors['source_wallet'] = "Transfers must have a source wallet."
            if self.destination_wallet is None:
                errors['destination_wallet'] = "Transfers must have a destination wallet."
            if errors:
                raise ValidationError(errors)
            
            if self.source_wallet == self.destination_wallet:
                raise ValidationError("Cannot transfer to the same wallet.")
            
            if self.source_wallet.currency != self.destination_wallet.currency: # type: ignore
                raise ValidationError({'destination_wallet': "Currency must match source wallet."})

    def __str__(self):
        return f"{self.type} - {self.amount} ({self.status})"

class LedgerEntry(models.Model):
    """Immutable record of every balance change."""
    wallet = models.ForeignKey(
        Wallet,
        on_delete=models.PROTECT,
        related_name='ledger_entries'
    )
    transaction = models.ForeignKey(
        Transaction,
        on_delete=models.PROTECT,
        related_name='ledger_entries'
    )
    
    balance_before = models.DecimalField(max_digits=19, decimal_places=2)
    balance_after = models.DecimalField(max_digits=19, decimal_places=2)
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if self.pk and LedgerEntry.objects.filter(pk=self.pk).exists():
            raise ValueError("Ledger entries cannot be modified.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Ledger entries cannot be deleted.")
    
    def __str__(self):
        return f"Wallet {self.wallet.id}: {self.balance_before} -> {self.balance_after}" # type: ignore