from django.db import models


class LedgerEntry(models.Model):
    """Immutable record of every balance change."""
    wallet = models.ForeignKey(
        'wallets.Wallet',
        on_delete=models.PROTECT,
        related_name='ledger_entries'
    )
    transaction = models.ForeignKey(
        'transactions.Transaction',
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
