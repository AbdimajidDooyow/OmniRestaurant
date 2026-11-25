from collections import Counter

from django.db.models.deletion import ProtectedError
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from . import models as m
from .availability import OPEN_BOOKINGS


def active_operation(record):
    """Explain why an operational record must remain available."""
    if isinstance(record, m.Table):
        if record.guestsession_set.filter(active=True).exists():
            return 'This table has an active guest visit. Close it before archiving or deleting the table.'
        if record.reservation_set.filter(status__in=OPEN_BOOKINGS, end__gt=timezone.now()).exists():
            return 'This table has an upcoming or current reservation. Move or cancel it first.'
    elif isinstance(record, m.MenuCategory):
        if record.menuitem_set.filter(archived_at__isnull=True).exists():
            return 'This category has active menu items. Move or archive those items first.'
    elif isinstance(record, m.Ingredient):
        if record.recipeingredient_set.filter(archived_at__isnull=True).exists():
            return 'This ingredient is used in active recipes. Replace it or archive those recipe entries first.'
    elif isinstance(record, m.Modifier):
        if record.orderlinemodifier_set.exclude(line__order__status='SETTLED').exists():
            return 'This modifier is used by an unsettled order.'
        if record.menuitemmodifier_set.filter(archived_at__isnull=True).exists():
            return 'This modifier is offered on menu items. Archive those option links first.'
    elif isinstance(record, (m.MenuItem, m.RecipeIngredient)):
        item = record if isinstance(record, m.MenuItem) else record.item
        if item.orderline_set.exclude(order__status='SETTLED').exists():
            return 'This dish is used by an unsettled order. Finish settlement before retiring the dish or its recipe.'
    elif isinstance(record, m.MenuItemModifier):
        in_use = m.OrderLineModifier.objects.filter(line__item=record.item, modifier=record.modifier)
        if in_use.exclude(line__order__status='SETTLED').exists():
            return 'This option was selected on an unsettled order.'


def ensure_removable(record):
    reason = active_operation(record)
    if reason:
        raise ValidationError({'detail': reason})


def ensure_active_parents(record):
    for field in record._meta.fields:
        if field.is_relation and issubclass(field.related_model, m.Archivable):
            parent = getattr(record, field.name)
            if parent.archived_at is not None:
                raise ValidationError({'detail': f'Restore {parent} ({field.related_model._meta.verbose_name}) first.'})


def delete_catalog_record(record):
    ensure_removable(record)
    if isinstance(record, m.Ingredient) and record.stock:
        raise ValidationError({'detail': 'This ingredient still has stock on hand. Archive it to keep the inventory record.'})
    try:
        record.delete()
    except ProtectedError as exc:
        kinds = Counter(obj._meta.verbose_name_plural for obj in exc.protected_objects)
        dependencies = ', '.join(f'{count} {name}' for name, count in sorted(kinds.items()))
        hint = 'The record can stay archived.' if record.archived_at else 'Archive it to keep those records.'
        raise ValidationError({'detail': f'Permanent deletion is blocked by linked records ({dependencies}). {hint}'}) from exc
