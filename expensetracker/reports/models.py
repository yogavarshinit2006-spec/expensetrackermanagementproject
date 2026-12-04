from django.core.validators import MinValueValidator
from django.db import models


class Expense(models.Model):
    """A minimal expense record used by reports until the expense module is connected."""

    description = models.CharField(max_length=200)
    category = models.CharField(max_length=100)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )
    date = models.DateField(db_index=True)

    class Meta:
        ordering = ["-date", "-id"]
        verbose_name_plural = "expenses"

    def __str__(self):
        return f"{self.description} - {self.amount}"


class Income(models.Model):
    """A minimal income record used by reports until the income module is connected."""

    description = models.CharField(max_length=200)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )
    date = models.DateField(db_index=True)

    class Meta:
        ordering = ["-date", "-id"]

    def __str__(self):
        return f"{self.description} - {self.amount}"
