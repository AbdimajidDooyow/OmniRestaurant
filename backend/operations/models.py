from decimal import Decimal
from django.db import models
from django.core.validators import MinValueValidator
from accounts.models import Restaurant, User


def money():
    return models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])


def link(model):
    return models.ForeignKey(model, on_delete=models.PROTECT)


class Record(models.Model):
    restaurant = link(Restaurant)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Archivable(Record):
    archived_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        abstract = True


class Named(Archivable):
    name = models.CharField(max_length=100)

    class Meta:
        abstract = True
        unique_together = [('restaurant', 'name')]

    def __str__(self):
        return self.name


class Table(Named):
    capacity = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    zone = models.CharField(max_length=50, default='Dining room')

    @property
    def status(self):
        from django.utils import timezone
        if self.archived_at is not None:
            return 'ARCHIVED'
        now = timezone.now()
        if self.guestsession_set.filter(active=True).exists():
            return 'OCCUPIED'
        if self.reservation_set.filter(status__in=['PENDING','CONFIRMED'], start__lte=now, end__gt=now).exists():
            return 'RESERVED'
        return 'AVAILABLE'


class Reservation(Record):
    table = link(Table)
    guest = models.CharField(max_length=100)
    party = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    start = models.DateTimeField()
    end = models.DateTimeField()
    status = models.CharField(max_length=12, default='PENDING', db_index=True)


class GuestSession(Record):
    table = link(Table)
    reservation = models.OneToOneField(Reservation, null=True, on_delete=models.PROTECT)
    guest = models.CharField(max_length=100)
    party = models.PositiveSmallIntegerField()
    active = models.BooleanField(default=True)
    expected_end = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['table'], condition=models.Q(active=True), name='one_active_session')]


class MenuCategory(Named):
    pass


class Modifier(Named):
    price = money()


class MenuItem(Named):
    category = link(MenuCategory)
    price = money()
    available = models.BooleanField(default=True)


class MenuItemModifier(Archivable):
    item = link(MenuItem)
    modifier = link(Modifier)

    class Meta:
        unique_together = [('item','modifier')]


class Ingredient(Named):
    unit = models.CharField(max_length=20)
    stock = money()
    low_threshold = money()


    class Meta(Named.Meta):
        constraints = [models.CheckConstraint(condition=models.Q(stock__gte=0), name='stock_nonnegative')]


class RecipeIngredient(Archivable):
    item = link(MenuItem)
    ingredient = link(Ingredient)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])

    class Meta:
        unique_together = [('item','ingredient')]


class Order(Record):
    session = link(GuestSession)
    status = models.CharField(max_length=12, default='DRAFT', db_index=True)


class OrderLine(Record):
    order = link(Order)
    item = link(MenuItem)
    label = models.CharField(max_length=100)
    unit_price = money()
    quantity = models.PositiveSmallIntegerField()
    notes = models.CharField(max_length=300, blank=True)


class OrderLineModifier(Record):
    line = link(OrderLine)
    modifier = link(Modifier)
    label = models.CharField(max_length=100)
    price = money()


class KitchenTicket(Record):
    order = models.OneToOneField(Order, on_delete=models.PROTECT)
    status = models.CharField(max_length=12, default='QUEUED', db_index=True)
    started_at = models.DateTimeField(null=True)
    ready_at = models.DateTimeField(null=True)


class StockMovement(Record):
    ingredient = link(Ingredient)
    order = link(Order)
    quantity = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        unique_together = [('ingredient','order')]


class Bill(Record):
    order = link(Order)
    subtotal = money()
    discount = money()
    tax = money()
    total = money()
    paid = money()
    status = models.CharField(max_length=16, default='UNPAID')


    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(paid__gte=0, paid__lte=models.F('total')), name='bill_valid_balance')]


class BillLine(Record):
    bill = link(Bill)
    line = link(OrderLine)
    amount = money()


class Payment(Record):
    bill = link(Bill)
    amount = money()
    method = models.CharField(max_length=12)
    reference = models.UUIDField(unique=True)
    tendered = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    @property
    def change(self):
        return self.tendered - self.amount if self.tendered is not None else None


    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name='payment_amount_positive'),
            models.CheckConstraint(
                condition=models.Q(tendered__isnull=True) | models.Q(method='cash', tendered__gte=models.F('amount')),
                name='payment_valid_cash_tender',
            ),
        ]


class AuditLog(Record):
    actor = link(User)
    action = models.CharField(max_length=60)
    target = models.CharField(max_length=80)
