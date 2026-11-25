from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from django.db.models import Prefetch
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from . import models as m


BOOKING_ZONE = ZoneInfo('Africa/Mogadishu')
OPEN_BOOKINGS = ('PENDING', 'CONFIRMED')
DEFAULT_VISIT_MINUTES = 90


@dataclass(frozen=True)
class Window:
    kind: str
    start: datetime
    end: datetime | None

    def overlaps(self, start, end):
        return self.start < end and (self.end is None or start < self.end)


def validate_window(start, end, now):
    if end <= start or end <= now:
        raise ValidationError({'end': 'Choose an end time after arrival and in the future.'})


def schedules(tables, start, reservation_id=None):
    reservations = m.Reservation.objects.filter(status__in=OPEN_BOOKINGS, end__gt=start)
    if reservation_id is not None:
        reservations = reservations.exclude(pk=reservation_id)
    return tables.prefetch_related(
        Prefetch('reservation_set', queryset=reservations.order_by('start', 'pk'), to_attr='booked_windows'),
        Prefetch('guestsession_set', queryset=m.GuestSession.objects.filter(active=True).select_related('reservation'),
                 to_attr='active_visits'),
    )


def occupied_window(visit, now):
    end = visit.reservation.end if visit.reservation_id else visit.expected_end
    # A past estimate cannot make an unreleased table available.
    return Window('occupied', visit.created_at, end if end and end > now else None)


def check(table, start, end, party, now):
    occupied = occupied_window(table.active_visits[0], now) if table.active_visits else None
    windows = [Window('reservation', booking.start, booking.end) for booking in table.booked_windows]
    if occupied:
        windows.append(occupied)
    windows.sort(key=lambda window: window.start)
    conflicts = [window for window in windows if window.overlaps(start, end)]
    capacity_ok = party <= table.capacity
    expected_start = max(start, now) if capacity_ok else None
    if expected_start is not None and conflicts:
        length = end - start
        for window in windows:
            try:
                if not window.overlaps(expected_start, expected_start + length):
                    continue
            except OverflowError:
                expected_start = None
                break
            expected_start = window.end
            if expected_start is None:
                break
    return {
        'table': table.pk,
        'available': capacity_ok and not conflicts,
        'capacity': table.capacity,
        'capacity_ok': capacity_ok,
        'expected_start': expected_start,
        'conflicts': conflicts,
        'occupied': occupied,
    }


def describe(window):
    start = timezone.localtime(window.start, BOOKING_ZONE).strftime('%d %b %Y %H:%M')
    end = (timezone.localtime(window.end, BOOKING_ZONE).strftime('%d %b %Y %H:%M')
           if window.end else 'actual release (no reliable estimate)')
    label = 'Active visit' if window.kind == 'occupied' else 'Existing reservation'
    return f'{label}: {start} to {end} (Mogadishu time).'


def require_available(table, result):
    if result['available']:
        return
    issues = []
    if not result['capacity_ok']:
        issues.append(f'{table.name} seats at most {table.capacity} guests.')
    issues.extend(describe(window) for window in result['conflicts'])
    if result['conflicts'] and result['expected_start'] is not None:
        next_start = timezone.localtime(result['expected_start'], BOOKING_ZONE).strftime('%d %b %Y %H:%M')
        issues.append(f'Next estimated start: {next_start} (Mogadishu time).')
    raise ValidationError({'table': ' '.join(issues)})
