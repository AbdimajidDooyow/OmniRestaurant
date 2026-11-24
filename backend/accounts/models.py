from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models


class Restaurant(models.Model):
    name = models.CharField(max_length=100, unique=True)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=5, validators=[MinValueValidator(0), MaxValueValidator(100)])
    created_at = models.DateTimeField(auto_now_add=True)


class User(AbstractUser):
    ROLES = [(role, role.title()) for role in ('host', 'waiter', 'kitchen', 'cashier', 'manager')]
    restaurant = models.ForeignKey(Restaurant, on_delete=models.PROTECT, null=True)
    role = models.CharField(max_length=12, choices=ROLES)
