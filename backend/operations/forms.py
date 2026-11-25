from decimal import Decimal
from rest_framework import serializers as s


def key(**kwargs):
    return s.IntegerField(min_value=1, max_value=9223372036854775807, **kwargs)


class AvailabilityForm(s.Serializer):
    reservation = key(required=False)
    party = s.IntegerField(min_value=1, max_value=500)
    start = s.DateTimeField()
    end = s.DateTimeField()


class ReservationForm(AvailabilityForm):
    table = key()
    guest = s.CharField(max_length=100)


class ReservationKey(s.Serializer):
    reservation = key()


class SessionKey(s.Serializer):
    session = key()


class SeatForm(s.Serializer):
    reservation = key(required=False)
    table = key(required=False)
    guest = s.CharField(required=False, max_length=100)
    party = s.IntegerField(required=False, min_value=1, max_value=500)
    duration_minutes = s.IntegerField(required=False, min_value=1, max_value=1440)

    def validate(self, data):
        if 'reservation' not in data and not {'guest','party','table'} <= data.keys():
            raise s.ValidationError('Supply a table, guest and party size for a walk-in.')
        return data


class LineForm(s.Serializer):
    item = key()
    quantity = s.IntegerField(min_value=1, max_value=999)
    modifiers = s.ListField(child=key(), required=False, max_length=30)
    notes = s.CharField(max_length=300, required=False, allow_blank=True)


class CartForm(s.Serializer):
    order = key(required=False)
    session = key(required=False)
    lines = LineForm(many=True, allow_empty=False, max_length=100)

    def validate(self, data):
        if not ('session' in data or 'order' in data):
            raise s.ValidationError('Choose an active visit.')
        return data


class OrderKey(s.Serializer):
    order = key()


class SplitForm(OrderKey):
    mode = s.ChoiceField(choices=['full','equal','items'])
    count = s.IntegerField(min_value=2, max_value=50, required=False)
    groups = s.ListField(child=s.ListField(child=key(), allow_empty=False), max_length=50, required=False)
    discount_type = s.ChoiceField(choices=['fixed','percent'], default='fixed')
    discount = s.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal(0), default=0)


class PayForm(s.Serializer):
    bill = key()
    method = s.ChoiceField(choices=['cash','card','mobile'])
    reference = s.UUIDField()
    amount = s.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'))
    tendered = s.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'), required=False)

    def validate(self, data):
        if set(self.initial_data) - self.fields.keys():
            raise s.ValidationError('Only simulated payment fields are accepted.')
        tendered = data.get('tendered')
        if data['method'] == 'cash':
            # Legacy API callers may omit tender for exact-cash payments.
            data['tendered'] = data['amount'] if tendered is None else tendered
            if data['tendered'] < data['amount']:
                raise s.ValidationError({'tendered': 'Cash received must cover the payment amount.'})
        elif tendered is not None:
            raise s.ValidationError({'tendered': 'Cash received applies only to cash payments.'})
        return data
