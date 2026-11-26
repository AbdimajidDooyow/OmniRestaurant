from collections import defaultdict
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal
from django.db import connection, models, transaction, IntegrityError, OperationalError
from django.db.models import Sum, Exists, OuterRef, Value, When, Case, CharField
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework import serializers as s, viewsets, filters, mixins
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.generics import GenericAPIView
from rest_framework.views import exception_handler
from django_filters import rest_framework as df
from rest_framework.pagination import PageNumberPagination
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view, inline_serializer
from . import availability, catalog, models as m, forms
from .services import execute, audit, cents, require, owned

BUSINESS_ZONE = ZoneInfo('Africa/Mogadishu')

ALL = {'host','waiter','kitchen','cashier','manager'}


def errors(exc, context):
    if isinstance(exc, IntegrityError):
        exc = s.ValidationError('This change conflicts with an existing record.')
    response = exception_handler(exc, context)
    if response:
        response.data = {'errors': response.data}
    return response


class StaffPermission(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return user.is_authenticated and user.restaurant_id and (
            user.role == 'manager' or user.role in view.roles and request.method in view.allowed_staff_methods)


class TenantSerializer(s.ModelSerializer):
    def validate(self, data):
        model = self.Meta.model
        identity_fields = {
            m.MenuItemModifier: ('item', 'modifier'),
            m.RecipeIngredient: ('item', 'ingredient'),
        }.get(model, ('name',) if issubclass(model, m.Named) else ())
        if not identity_fields:
            return data
        fields = {key: data.get(key, getattr(self.instance, key, None)) for key in identity_fields}
        duplicate = model.objects.filter(restaurant_id=self.context['request'].user.restaurant_id, **fields)
        if self.instance:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        existing = duplicate.first()
        if existing:
            message = 'An archived record already uses these values. Restore it or choose different values.' if existing.archived_at else 'A record already uses these values.'
            raise s.ValidationError({'detail': message})
        return data

    def get_fields(self):
        fields = super().get_fields()
        user = getattr(self.context.get('request'), 'user', None)
        for field in fields.values():
            if isinstance(field, s.PrimaryKeyRelatedField) and field.queryset is not None:
                field.queryset = field.queryset.filter(restaurant_id=getattr(user,'restaurant_id',None))
                if issubclass(field.queryset.model, m.Archivable):
                    field.queryset = field.queryset.filter(archived_at__isnull=True)
                    field.error_messages['does_not_exist'] = 'Choose an active record from this restaurant.'
        return fields


def serializer(model, **extra):
    meta = type('Meta', (), {'model':model, 'exclude':['restaurant'], 'validators':[]})
    return type(model.__name__+'Serializer',(TenantSerializer,),{'Meta':meta, **extra})


LineOption = serializer(m.OrderLineModifier)
Line = serializer(m.OrderLine, modifiers=LineOption(source='orderlinemodifier_set',many=True,read_only=True))
OrderData = serializer(m.Order, lines=Line(source='orderline_set',many=True,read_only=True),
                       table_name=s.CharField(source='session.table.name',read_only=True))
TicketData = serializer(m.KitchenTicket, details=OrderData(source='order',read_only=True))
PaymentData = serializer(m.Payment, change=s.DecimalField(max_digits=12, decimal_places=2, read_only=True, allow_null=True))
RESOURCES = [
    ('tables',m.Table,ALL,True,serializer(m.Table,status=s.CharField(source='floor_status',read_only=True))),
    ('reservations',m.Reservation,{'host'},False,
     serializer(m.Reservation, table_name=s.CharField(source='table.name', read_only=True))),
    ('sessions',m.GuestSession,{'host','waiter','cashier'},False,
     serializer(m.GuestSession, has_orders=s.BooleanField(read_only=True),
                table_name=s.CharField(source='table.name', read_only=True))),
    ('categories',m.MenuCategory,{'waiter'},True,None), ('items',m.MenuItem,{'waiter'},True,None),
    ('modifiers',m.Modifier,{'waiter'},True,None), ('options',m.MenuItemModifier,{'waiter'},True,None),
    ('ingredients',m.Ingredient,set(),True,None), ('recipes',m.RecipeIngredient,set(),True,None),
    ('orders',m.Order,{'waiter','cashier'},False,OrderData),
    ('tickets',m.KitchenTicket,{'kitchen','waiter'},False,TicketData),
    ('bills',m.Bill,{'cashier'},False,serializer(m.Bill, table_name=s.CharField(source='order.session.table.name', read_only=True))), ('payments',m.Payment,{'cashier'},False,PaymentData),
    ('movements',m.StockMovement,set(),False,None), ('audit',m.AuditLog,set(),False,None)
]


class CollectionPagination(PageNumberPagination):
    page_size_query_param = 'page_size'
    max_page_size = 100


class TenantFilters(df.FilterSet):
    @classmethod
    def filter_for_field(cls, field, field_name, lookup_expr=None):
        # Filter by a scalar ID without validating it against another tenant's rows.
        if isinstance(field, models.ForeignKey) and lookup_expr in (None, 'exact'):
            return df.NumberFilter(field_name=field_name + '_id')
        return super().filter_for_field(field, field_name, lookup_expr)


class TenantFilterBackend(df.DjangoFilterBackend):
    filterset_base = TenantFilters


class TableFilters(TenantFilters):
    status = df.ChoiceFilter(field_name='floor_status', choices=[(v, v) for v in ('AVAILABLE', 'RESERVED', 'OCCUPIED', 'ARCHIVED')])

    class Meta:
        model = m.Table
        fields = ['status', 'zone']


class OrderFilters(TenantFilters):
    active = df.BooleanFilter(field_name='session__active')
    settled = df.BooleanFilter(method='filter_settled')

    def filter_settled(self, queryset, name, value):
        if value:
            return queryset.filter(status='SETTLED')
        return queryset.exclude(status='SETTLED')

    class Meta:
        model = m.Order
        fields = ['status', 'session', 'active', 'settled']


class TicketFilters(TenantFilters):
    active = df.BooleanFilter(method='filter_active')

    def filter_active(self, queryset, name, value):
        live = {'order__status__in': ['CONFIRMED', 'PREPARING', 'READY']}
        return queryset.filter(**live) if value else queryset.exclude(**live)

    class Meta:
        model = m.KitchenTicket
        fields = ['status', 'order', 'active']


class BillFilters(TenantFilters):
    outstanding = df.BooleanFilter(method='filter_outstanding')

    def filter_outstanding(self, queryset, name, value):
        return queryset.exclude(status='PAID') if value else queryset.filter(status='PAID')

    class Meta:
        model = m.Bill
        fields = ['status', 'order', 'outstanding']


class Resource(viewsets.ReadOnlyModelViewSet):
    permission_classes = [StaffPermission]
    allowed_staff_methods = ['GET','HEAD','OPTIONS']
    filter_backends = [filters.SearchFilter, TenantFilterBackend]
    pagination_class = CollectionPagination

    def get_queryset(self):
        qs = self.queryset.filter(restaurant_id=getattr(self.request.user,'restaurant_id',None)).order_by('-pk')
        if qs.model == m.Table:
            now = timezone.now()
            occupied = m.GuestSession.objects.filter(table_id=OuterRef('pk'), active=True)
            booked = m.Reservation.objects.filter(table_id=OuterRef('pk'),status__in=['PENDING','CONFIRMED'],
                                                   start__lte=now,end__gt=now)
            qs = qs.annotate(floor_status=Case(When(archived_at__isnull=False,then=Value('ARCHIVED')),
                             When(Exists(occupied),then=Value('OCCUPIED')),
                             When(Exists(booked),then=Value('RESERVED')),default=Value('AVAILABLE'),output_field=CharField()))
        if qs.model == m.Order:
            if getattr(self.request.user, 'role', None) == 'cashier':
                qs = qs.filter(status__in=['SERVED', 'SETTLED'])
            qs = qs.select_related('session__table').prefetch_related('orderline_set__orderlinemodifier_set')
        if qs.model == m.GuestSession:
            qs = qs.select_related('table').annotate(has_orders=Exists(m.Order.objects.filter(session_id=OuterRef('pk'))))
        if qs.model == m.Reservation:
            qs = qs.select_related('table')
        if qs.model == m.Bill:
            qs = qs.select_related('order__session__table')
        if qs.model == m.KitchenTicket:
            qs = qs.select_related('order__session__table').prefetch_related('order__orderline_set__orderlinemodifier_set')
        return qs


@extend_schema_view(list=extend_schema(parameters=[
    OpenApiParameter('archived', str, enum=['false', 'true', 'all'], description='Manager catalog view. Defaults to operational records.'),
]))
class Catalog(mixins.CreateModelMixin,mixins.UpdateModelMixin,mixins.DestroyModelMixin,Resource):
    def get_queryset(self):
        qs = super().get_queryset()
        manager = getattr(self.request.user, 'role', None) == 'manager'
        if manager and self.action == 'list':
            archived = self.request.query_params.get('archived')
            if archived in ('true', 'false'):
                return qs.filter(archived_at__isnull=archived == 'false')
            if archived == 'all':
                return qs
            if archived is not None:
                raise s.ValidationError({'archived': 'Choose false, true or all.'})
        if manager and self.action != 'list':
            return qs
        qs = qs.filter(archived_at__isnull=True)
        for field in qs.model._meta.fields:
            if field.is_relation and issubclass(field.related_model, m.Archivable):
                qs = qs.filter(**{field.name + '__archived_at__isnull': True})
        return qs

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        m.Restaurant.objects.select_for_update().get(pk=request.user.restaurant_id)
        obj = self.get_object()
        audit(request.user,'remove',obj)
        catalog.delete_catalog_record(obj)
        return Response(status=204)

    @action(detail=True, methods=['post'])
    @extend_schema(request=None)
    def archive(self, request, *args, **kwargs):
        return self.set_archived(request, True)

    @action(detail=True, methods=['post'])
    @extend_schema(request=None)
    def restore(self, request, *args, **kwargs):
        return self.set_archived(request, False)

    @transaction.atomic
    def set_archived(self, request, archived):
        m.Restaurant.objects.select_for_update().get(pk=request.user.restaurant_id)
        obj = self.get_object()
        if (obj.archived_at is not None) != archived:
            if archived:
                catalog.ensure_removable(obj)
            else:
                catalog.ensure_active_parents(obj)
            obj.archived_at = timezone.now() if archived else None
            obj.save(update_fields=['archived_at', 'updated_at'])
            audit(request.user, 'archive' if archived else 'restore', obj)
        return Response(self.get_serializer(obj).data)

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        m.Restaurant.objects.select_for_update().get(pk=request.user.restaurant_id)
        return super().create(request,*args,**kwargs)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        m.Restaurant.objects.select_for_update().get(pk=request.user.restaurant_id)
        return super().update(request,*args,**kwargs)

    def perform_create(self, serializer):
        obj = serializer.save(restaurant=self.request.user.restaurant)
        audit(self.request.user,'create',obj)

    def perform_update(self, serializer):
        require(serializer.instance.archived_at is None, 'Restore this record before editing it.')
        if isinstance(serializer.instance, (m.MenuItemModifier, m.RecipeIngredient)):
            if any(field in serializer.validated_data for field in ('item', 'modifier', 'ingredient')):
                catalog.ensure_removable(serializer.instance)
        if isinstance(serializer.instance, m.MenuItem) and serializer.validated_data.get('available') is False:
            require(not serializer.instance.orderline_set.filter(order__status='DRAFT').exists(),
                    'This dish is on a draft order. Update the draft before marking the dish unavailable.')
        if isinstance(serializer.instance, m.Ingredient) and 'unit' in serializer.validated_data:
            ingredient = serializer.instance
            if serializer.validated_data['unit'] != ingredient.unit:
                require(not ingredient.recipeingredient_set.exists() and not ingredient.stockmovement_set.exists(),
                        'This unit is used by recipes or stock history. Create a new ingredient for a different unit.')
        if isinstance(serializer.instance,m.Table) and 'capacity' in serializer.validated_data:
            table = serializer.instance
            limit = serializer.validated_data['capacity']
            require(not table.guestsession_set.filter(active=True,party__gt=limit).exists() and
                    not table.reservation_set.filter(status__in=['PENDING','CONFIRMED'],party__gt=limit,end__gt=timezone.now()).exists(),
                    'An active visit or booking requires more seats.')
        audit(self.request.user,'edit',serializer.save())


def register(router):
    filter_classes = {m.Table: TableFilters, m.Order: OrderFilters, m.KitchenTicket: TicketFilters, m.Bill: BillFilters}
    related_search = {
        m.Reservation: ['table__name'], m.MenuItem: ['category__name'],
        m.MenuItemModifier: ['item__name', 'modifier__name'],
        m.RecipeIngredient: ['item__name', 'ingredient__name'],
        m.Order: ['=id', 'session__table__name', 'session__guest', 'orderline__label'],
    }
    for name, model, roles, writable, schema in RESOURCES:
        names = {f.name for f in model._meta.fields}
        view = type(model.__name__+'View',(Catalog if writable else Resource,),{
            'queryset':model.objects.all(), 'roles':roles, 'serializer_class':schema or serializer(model),
            'search_fields':sorted(names & {'name','guest','zone','action','target','status','unit'}) + related_search.get(model, []),
            'filterset_class': filter_classes.get(model),
            'filterset_fields':list(names & {'status','category','table','available','active','session','order','bill','item'})})
        router.register(name,view,basename=name)


ACTIONS = {'reserve':('host',forms.ReservationForm),'accept':('host',forms.ReservationKey),
           'cancel':('host',forms.ReservationKey),'seat':('host',forms.SeatForm),
           'release':('host',forms.SessionKey),
           'cart':('waiter',forms.CartForm),'confirm':('waiter',forms.OrderKey),'serve':('waiter',forms.OrderKey),
           'prepare':('kitchen',forms.OrderKey),'ready':('kitchen',forms.OrderKey),
           'split':('cashier',forms.SplitForm),'pay':('cashier',forms.PayForm)}


class Action(GenericAPIView):
    permission_classes = [StaffPermission]
    allowed_staff_methods = ['POST']

    @extend_schema(responses=inline_serializer('ActionResult',{'id':s.IntegerField()}))
    def post(self, request):
        form = self.get_serializer(data=request.data)
        form.is_valid(raise_exception=True)
        result = execute(request.user,self.command,form.validated_data)
        return Response({'id':result.pk})


class AvailabilityWindow(s.Serializer):
    kind = s.ChoiceField(choices=['occupied', 'reservation'])
    start = s.DateTimeField()
    end = s.DateTimeField(allow_null=True)


class TableAvailabilityData(s.Serializer):
    table = s.IntegerField()
    available = s.BooleanField()
    capacity = s.IntegerField()
    capacity_ok = s.BooleanField()
    expected_start = s.DateTimeField(allow_null=True)
    conflicts = AvailabilityWindow(many=True)
    occupied = AvailabilityWindow(allow_null=True)


class TableAvailability(GenericAPIView):
    serializer_class = forms.AvailabilityForm
    permission_classes = [StaffPermission]
    roles = {'host'}
    allowed_staff_methods = ['GET']

    @extend_schema(parameters=[forms.AvailabilityForm], responses=TableAvailabilityData(many=True))
    def get(self, request):
        form = self.get_serializer(data=request.query_params)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        now = timezone.now()
        availability.validate_window(data['start'], data['end'], now)
        reservation_id = data.get('reservation')
        if reservation_id is not None:
            reservation = owned(request.user, m.Reservation, reservation_id)
            require(reservation.status in availability.OPEN_BOOKINGS, 'Only open reservations can be edited.')
        tables = m.Table.objects.filter(restaurant=request.user.restaurant, archived_at__isnull=True).order_by('name', 'pk')
        tables = availability.schedules(tables, data['start'], reservation_id)
        results = [availability.check(table, data['start'], data['end'], data['party'], now) for table in tables]
        return Response(TableAvailabilityData(results, many=True).data)

class MeForm(s.Serializer):
    username = s.CharField()
    role = s.CharField()
    restaurant = s.CharField()
    tax_rate = s.DecimalField(max_digits=5,decimal_places=2)


class Me(GenericAPIView):
    serializer_class = MeForm
    permission_classes = [StaffPermission]
    roles = ALL
    allowed_staff_methods = ['GET']

    def get(self,request):
        user = request.user
        return Response({'username':user.username,'role':user.role,'restaurant':user.restaurant.name,'tax_rate':user.restaurant.tax_rate})


class SettingsForm(s.Serializer):
    name = s.CharField(max_length=100)
    tax_rate = s.DecimalField(max_digits=5,decimal_places=2,min_value=0,max_value=100)


class Settings(GenericAPIView):
    serializer_class = SettingsForm
    permission_classes = [StaffPermission]
    roles = set()

    @transaction.atomic
    def patch(self,request):
        form = self.get_serializer(data=request.data)
        form.is_valid(raise_exception=True)
        row = m.Restaurant.objects.select_for_update().get(pk=request.user.restaurant_id)
        row.name,row.tax_rate = form.validated_data['name'],form.validated_data['tax_rate']
        row.save()
        audit(request.user,'settings',row)
        return Response(form.data)


class ReportDates(s.Serializer):
    start = s.DateField(required=False)
    end = s.DateField(required=False)

    def validate(self, data):
        today = timezone.localdate(timezone=BUSINESS_ZONE)
        end = data.get('end', today)
        start = data.get('start', end - timedelta(days=min(6, end.toordinal() - 1)))
        if start > today or end > today:
            raise s.ValidationError('Report dates cannot be after today in Mogadishu.')
        if start > end or (end - start).days > 365:
            raise s.ValidationError('Choose an ordered date range of up to 366 days.')
        return {'start': start, 'end': end}

class Reports(GenericAPIView):
    serializer_class = ReportDates
    permission_classes = [StaffPermission]
    roles = set()

    @extend_schema(parameters=[ReportDates],responses=dict)
    def get(self,request):
        form = ReportDates(data=request.query_params)
        form.is_valid(raise_exception=True)
        start, end = form.validated_data['start'], form.validated_data['end']
        scope = dict(restaurant=request.user.restaurant)
        first = datetime.combine(start, time.min, BUSINESS_ZONE)
        stop = datetime.combine(end + timedelta(days=1), time.min, BUSINESS_ZONE)
        now = timezone.now()
        payments = m.Payment.objects.filter(**scope, created_at__gte=first, created_at__lt=stop, created_at__lte=now)
        completed = m.Order.objects.filter(**scope, status='SETTLED', updated_at__gte=first,
                                          updated_at__lt=stop, updated_at__lte=now)
        methods, daily = defaultdict(Decimal), defaultdict(Decimal)
        buckets = payments.annotate(day=TruncDate('created_at', tzinfo=BUSINESS_ZONE)).values('day', 'method').annotate(total=Sum('amount'))
        for bucket in buckets:
            methods[bucket['method']] += bucket['total']
            daily[bucket['day'].isoformat()] += bucket['total']
        revenue = sum(methods.values(),Decimal(0))
        count = completed.count()
        settled = m.Bill.objects.filter(order__in=completed).aggregate(total=Sum('total'))['total'] or Decimal(0)
        popular = m.OrderLine.objects.filter(order__in=completed).values('label').annotate(quantity=Sum('quantity')).order_by('-quantity','label')[:10]
        return Response(dict(revenue=revenue,completed=count,average=cents(settled/count) if count else 0,
                             methods=methods,daily=daily,popular=list(popular)))


class Health(GenericAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    @extend_schema(responses=dict)
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
                cursor.fetchone()
        except OperationalError:
            return Response({'status': 'unavailable', 'database': 'postgresql'}, status=503)
        return Response({'status':'ok','database':'postgresql'})
