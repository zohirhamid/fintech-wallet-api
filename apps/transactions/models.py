# app/transaction/models.py
from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from decimal import Decimal
from django.db.models import Q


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
        'wallets.Wallet',
        on_delete=models.PROTECT,
        related_name='outgoing_transactions',
        null=True,
        blank=True
    )
    destination_wallet = models.ForeignKey(
        'wallets.Wallet',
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