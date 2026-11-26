from collections import defaultdict
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError
from . import models as m
from . import availability

CENT = Decimal('0.01')
MAX_MONEY = Decimal('9999999999.99')


def cents(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def owned(user, model, pk):
    try:
        return model.objects.get(pk=pk, restaurant_id=user.restaurant_id)
    except model.DoesNotExist:
        raise NotFound()


def audit(user, action, obj):
    m.AuditLog.objects.create(restaurant_id=user.restaurant_id, actor=user, action=action,
                              target=f'{obj._meta.model_name} #{obj.pk}')


def scheduled_table(user, table_id, start, reservation_id=None):
    tables = m.Table.objects.filter(restaurant=user.restaurant, pk=table_id)
    table = availability.schedules(tables, start, reservation_id).first()
    if table is None:
        raise NotFound()
    require(table.archived_at is None, 'This table is archived. Restore it before booking or seating.')
    return table


def reservation(user, data, pk=None):
    row = owned(user, m.Reservation, pk) if pk else m.Reservation(restaurant=user.restaurant)
    require(row.status in ('PENDING','CONFIRMED'), 'Only open reservations can be edited.')
    now = timezone.now()
    availability.validate_window(data['start'], data['end'], now)
    table = scheduled_table(user, data['table'], data['start'], pk)
    result = availability.check(table, data['start'], data['end'], data['party'], now)
    availability.require_available(table, result)
    for key in ('guest','party','start','end'):
        setattr(row, key, data[key])
    row.table = table
    row.save()
    return row


def seat(user, data):
    now = timezone.now()
    res = owned(user, m.Reservation, data['reservation']) if data.get('reservation') else None
    if res:
        require(res.status == 'CONFIRMED', 'Only confirmed reservations can be seated.')
        require(res.start <= now < res.end, availability.describe(availability.Window('reservation', res.start, res.end))
                + ' Seat guests within this window.')
        table_id, guest, party, expected_end = res.table_id, res.guest, res.party, res.end
    else:
        table_id, guest, party = data['table'], data['guest'], data['party']
        expected_end = now + timedelta(minutes=data.get('duration_minutes', availability.DEFAULT_VISIT_MINUTES))
    table = scheduled_table(user, table_id, now, res.pk if res else None)
    if table.active_visits:
        active = availability.occupied_window(table.active_visits[0], now)
        raise ValidationError({'table': availability.describe(active) + ' The visit must be released before seating.'})
    availability.require_available(table, availability.check(table, now, expected_end, party, now))
    if res:
        res.status = 'SEATED'
        res.save()
    return m.GuestSession.objects.create(restaurant=user.restaurant, table=table, reservation=res,
                                         guest=guest, party=party, expected_end=expected_end)


def save_cart(user, data):
    if data.get('order'):
        order = owned(user, m.Order, data['order'])
        require(order.status == 'DRAFT', 'Only drafts can be edited.')
        m.OrderLineModifier.objects.filter(line__order=order).delete()
        order.orderline_set.all().delete()
    else:
        session = owned(user, m.GuestSession, data['session'])
        require(session.active, 'This visit has closed.')
        order = m.Order.objects.create(restaurant=user.restaurant, session=session)
    subtotal = Decimal(0)
    for entry in data['lines']:
        item = owned(user, m.MenuItem, entry['item'])
        require(item.archived_at is None and item.category.archived_at is None and item.available,
                f'{item.name} is unavailable.')
        selected = entry.get('modifiers', [])
        options = list(m.Modifier.objects.filter(menuitemmodifier__item=item, pk__in=selected,
                                                archived_at__isnull=True, menuitemmodifier__archived_at__isnull=True))
        require(len(options) == len(selected), 'Choose modifiers offered for this dish.')
        price = item.price + sum(option.price for option in options)
        subtotal += price * entry['quantity']
        require(subtotal <= MAX_MONEY, 'Order subtotal exceeds the supported amount.')
        line = order.orderline_set.create(restaurant=user.restaurant, item=item, label=item.name,
                unit_price=price, quantity=entry['quantity'], notes=entry.get('notes',''))
        for option in options:
            line.orderlinemodifier_set.create(restaurant=user.restaurant, modifier=option,
                                             price=option.price, label=option.name)
    return order


def advance(user, action, order):
    transitions = {'confirm': ('DRAFT','CONFIRMED'), 'prepare': ('CONFIRMED','PREPARING'),
                   'ready': ('PREPARING','READY'), 'serve': ('READY','SERVED')}
    before, after = transitions[action]
    require(order.status == before, f'Order must be {before.lower()}.')
    if action == 'confirm':
        needed = defaultdict(Decimal)
        for line in order.orderline_set.select_related('item').prefetch_related('item__recipeingredient_set'):
            require(line.item.available, f'{line.label} is unavailable.')
            for recipe in line.item.recipeingredient_set.all():
                if recipe.archived_at is not None:
                    continue
                needed[recipe.ingredient_id] += line.quantity * recipe.quantity
        for ingredient in m.Ingredient.objects.select_for_update().filter(pk__in=needed).order_by('pk'):
            qty = needed[ingredient.pk]
            require(ingredient.stock >= qty, f'Insufficient stock for {ingredient.name}.')
            ingredient.stock -= qty
            ingredient.save()
            m.StockMovement.objects.create(restaurant=user.restaurant, ingredient=ingredient, order=order, quantity=-qty)
        m.KitchenTicket.objects.create(restaurant=user.restaurant, order=order)
    elif action in ('prepare','ready'):
        ticket = order.kitchenticket
        ticket.status = after
        setattr(ticket, 'started_at' if action == 'prepare' else 'ready_at', timezone.now())
        ticket.save()
    order.status = after
    order.save()
    return order


def allocate(total, weights):
    # Cumulative rounding preserves every cent, including the last share.
    denominator = sum(weights)
    previous = cumulative = Decimal(0)
    values = []
    for weight in weights:
        cumulative += weight
        end = cents(total * cumulative / denominator) if denominator else Decimal(0)
        values.append(end - previous)
        previous = end
    return values


def close_if_paid(order):
    if not order.bill_set.exclude(status='PAID').exists():
        order.status = 'SETTLED'
        order.save()
        if not order.session.order_set.exclude(status='SETTLED').exists():
            order.session.active = False
            order.session.save()


def split(user, data):
    order = owned(user, m.Order, data['order'])
    require(order.status == 'SERVED' and not order.bill_set.exists(), 'Order must be served and unbilled.')
    lines = list(order.orderline_set.order_by('pk'))
    amounts = {line.pk: line.unit_price * line.quantity for line in lines}
    subtotal = sum(amounts.values())
    discount = data.get('discount', Decimal(0))
    if data.get('discount_type') == 'percent':
        require(discount <= 100, 'Percentage exceeds 100.')
        discount = cents(subtotal * discount / 100)
    require(discount <= subtotal, 'Discount exceeds subtotal.')
    mode = data['mode']
    if mode == 'items':
        groups = data.get('groups', [])
        require(groups and all(groups) and sorted(k for group in groups for k in group) == sorted(amounts),
                'Assign each order line to exactly one bill.')
        allocations = [{k:amounts[k] for k in group} for group in groups]
    else:
        count = data.get('count', 2) if mode == 'equal' else 1
        allocations = [{} for _ in range(count)]
        # Split successive line values along cumulative targets to balance bill subtotals.
        running = Decimal(0)
        for key, value in amounts.items():
            running += value
            # Distribute whole cents cyclically to avoid negative line shares.
            base, extra = divmod(int(value * 100), count)
            offset = int((running-value)*100) % count
            for i, group in enumerate(allocations):
                group[key] = CENT * (base + (((i-offset) % count) < extra))
    weights = [sum(group.values()) for group in allocations]
    discounts = allocate(discount, weights)
    taxable = [w-d for w,d in zip(weights, discounts)]
    taxes = allocate(cents(sum(taxable)*user.restaurant.tax_rate/100), taxable)
    if mode == 'equal':
        def equal_parts(amount):
            base, remainder = divmod(int(amount * 100), count)
            return [CENT * (base + (index < remainder)) for index in range(count)]
        net = subtotal - discount
        bases = equal_parts(net)
        totals = equal_parts(net + cents(net * user.restaurant.tax_rate / 100))
        discounts = [gross - base for gross, base in zip(weights, bases)]
        taxes = [total - base for total, base in zip(totals, bases)]
    for group, sub, disc, tax in zip(allocations, weights, discounts, taxes):
        total = sub-disc+tax
        require(total <= MAX_MONEY, 'Bill total exceeds the supported amount. Use a split or discount.')
        bill = order.bill_set.create(restaurant=user.restaurant, subtotal=sub, discount=disc, tax=tax,
                                     total=total, status='UNPAID' if total else 'PAID')
        for key, amount in group.items():
            bill.billline_set.create(restaurant=user.restaurant, line_id=key, amount=amount)
    close_if_paid(order)
    return order


def pay(user, data):
    bill = owned(user, m.Bill, data['bill'])
    amount = data['amount']
    tendered = data.get('tendered') if data['method'] == 'cash' else None
    if data['method'] == 'cash' and tendered is None:
        tendered = amount
    existing = m.Payment.objects.filter(reference=data['reference'], restaurant=user.restaurant).first()
    if existing:
        previous_tender = existing.tendered
        if existing.method == 'cash' and previous_tender is None:
            previous_tender = existing.amount
        require((existing.bill_id, existing.amount, existing.method, previous_tender)
                == (bill.pk, amount, data['method'], tendered), 'Payment reference already used.')
        return existing
    require(bill.status != 'PAID' and amount <= bill.total-bill.paid, 'Payment exceeds the outstanding balance.')
    payment = bill.payment_set.create(restaurant=user.restaurant, amount=amount, method=data['method'],
                                      reference=data['reference'], tendered=tendered)
    bill.paid += amount
    bill.status = 'PAID' if bill.paid == bill.total else 'PARTIALLY_PAID'
    bill.save()
    close_if_paid(bill.order)
    audit(user, 'pay', payment)
    return payment


@transaction.atomic
def execute(user, action, data):
    # Serialize operational writes per restaurant. Separate restaurants proceed independently.
    user.restaurant = m.Restaurant.objects.select_for_update().get(pk=user.restaurant_id)
    if action == 'reserve':
        result = reservation(user, data, data.get('reservation'))
    elif action in ('accept','cancel'):
        result = owned(user, m.Reservation, data['reservation'])
        allowed = ['PENDING'] if action == 'accept' else ['PENDING','CONFIRMED']
        require(result.status in allowed, 'Reservation cannot make this transition.')
        if action == 'accept':
            now = timezone.now()
            require(result.end > now, 'This reservation has expired.')
            table = scheduled_table(user, result.table_id, result.start, result.pk)
            availability.require_available(table, availability.check(table, result.start, result.end, result.party, now))
        result.status = 'CONFIRMED' if action == 'accept' else 'CANCELLED'
        result.save()
    elif action == 'seat':
        result = seat(user, data)
    elif action == 'release':
        result = owned(user, m.GuestSession, data['session'])
        require(result.active and not result.order_set.exists(), 'Only active visits without orders can be released.')
        result.active = False
        result.save()
    elif action == 'cart':
        result = save_cart(user, data)
    elif action in ('confirm','prepare','ready','serve'):
        result = advance(user, action, owned(user, m.Order, data['order']))
    elif action == 'split':
        result = split(user, data)
    elif action == 'pay':
        return pay(user, data)
    audit(user, action, result)
    return result
