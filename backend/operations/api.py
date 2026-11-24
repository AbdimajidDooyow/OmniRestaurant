from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from django.db import connection, transaction, IntegrityError
from django.db.models import Sum, Exists, OuterRef, Value, When, Case, CharField
from django.utils import timezone
from rest_framework import serializers as s, viewsets, filters, mixins
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.generics import GenericAPIView
from rest_framework.views import exception_handler
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema, inline_serializer
from . import models as m, forms
from .services import execute, audit, cents, require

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
    def get_fields(self):
        fields = super().get_fields()
        user = getattr(self.context.get('request'), 'user', None)
        for field in fields.values():
            if isinstance(field, s.PrimaryKeyRelatedField) and field.queryset is not None:
                field.queryset = field.queryset.filter(restaurant_id=getattr(user,'restaurant_id',None))
        return fields


def serializer(model, **extra):
    meta = type('Meta', (), {'model':model, 'exclude':['restaurant'], 'validators':[]})
    return type(model.__name__+'Serializer',(TenantSerializer,),{'Meta':meta, **extra})


LineOption = serializer(m.OrderLineModifier)
Line = serializer(m.OrderLine, modifiers=LineOption(source='orderlinemodifier_set',many=True,read_only=True))
OrderData = serializer(m.Order, lines=Line(source='orderline_set',many=True,read_only=True),
                       table_name=s.CharField(source='session.table.name',read_only=True))
TicketData = serializer(m.KitchenTicket, details=OrderData(source='order',read_only=True))
RESOURCES = [
    ('tables',m.Table,ALL,True,serializer(m.Table,status=s.CharField(source='floor_status',read_only=True))),
    ('reservations',m.Reservation,{'host'},False,None),
    ('sessions',m.GuestSession,{'host','waiter','cashier'},False,None),
    ('categories',m.MenuCategory,{'waiter'},True,None), ('items',m.MenuItem,{'waiter'},True,None),
    ('modifiers',m.Modifier,{'waiter'},True,None), ('options',m.MenuItemModifier,{'waiter'},True,None),
    ('ingredients',m.Ingredient,set(),True,None), ('recipes',m.RecipeIngredient,set(),True,None),
    ('orders',m.Order,{'waiter','cashier'},False,OrderData),
    ('tickets',m.KitchenTicket,{'kitchen','waiter'},False,TicketData),
    ('bills',m.Bill,{'cashier'},False,None), ('payments',m.Payment,{'cashier'},False,None),
    ('movements',m.StockMovement,set(),False,None), ('audit',m.AuditLog,set(),False,None)
]


class Resource(viewsets.ReadOnlyModelViewSet):
    permission_classes = [StaffPermission]
    allowed_staff_methods = ['GET','HEAD','OPTIONS']
    filter_backends = [filters.SearchFilter,DjangoFilterBackend]

    def get_queryset(self):
        qs = self.queryset.filter(restaurant_id=getattr(self.request.user,'restaurant_id',None)).order_by('-pk')
        if qs.model == m.Table:
            now = timezone.now()
            occupied = m.GuestSession.objects.filter(table_id=OuterRef('pk'), active=True)
            booked = m.Reservation.objects.filter(table_id=OuterRef('pk'),status__in=['PENDING','CONFIRMED'],
                                                   start__lte=now,end__gt=now)
            qs = qs.annotate(floor_status=Case(When(Exists(occupied),then=Value('OCCUPIED')),
                             When(Exists(booked),then=Value('RESERVED')),default=Value('AVAILABLE'),output_field=CharField()))
        if qs.model == m.Order:
            qs = qs.select_related('session__table').prefetch_related('orderline_set__orderlinemodifier_set')
        if qs.model == m.KitchenTicket:
            qs = qs.select_related('order__session__table').prefetch_related('order__orderline_set__orderlinemodifier_set')
        return qs


class Catalog(mixins.CreateModelMixin,mixins.UpdateModelMixin,mixins.DestroyModelMixin,Resource):
    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        m.Restaurant.objects.select_for_update().get(pk=request.user.restaurant_id)
        obj = self.get_object()
        audit(request.user,'remove',obj)
        obj.delete()
        return Response(status=204)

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
        if isinstance(serializer.instance,m.Table) and 'capacity' in serializer.validated_data:
            table = serializer.instance
            limit = serializer.validated_data['capacity']
            require(not table.guestsession_set.filter(active=True,party__gt=limit).exists() and
                    not table.reservation_set.filter(status__in=['PENDING','CONFIRMED'],party__gt=limit,end__gt=timezone.now()).exists(),
                    'An active visit or booking requires more seats.')
        audit(self.request.user,'edit',serializer.save())


def register(router):
    for name, model, roles, writable, schema in RESOURCES:
        names = {f.name for f in model._meta.fields}
        view = type(model.__name__+'View',(Catalog if writable else Resource,),{
            'queryset':model.objects.all(), 'roles':roles, 'serializer_class':schema or serializer(model),
            'search_fields':list(names & {'name','guest','zone','action','target'}),
            'filterset_fields':list(names & {'status','category','table','available','active','session','order','bill','item'})})
        router.register(name,view,basename=name)


ACTIONS = {'reserve':('host',forms.ReservationForm),'accept':('host',forms.ReservationKey),
           'cancel':('host',forms.ReservationKey),'seat':('host',forms.SeatForm),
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


class Reports(GenericAPIView):
    serializer_class = ReportDates
    permission_classes = [StaffPermission]
    roles = set()

    @extend_schema(parameters=[ReportDates],responses=dict)
    def get(self,request):
        form = ReportDates(data=request.query_params)
        form.is_valid(raise_exception=True)
        end = form.validated_data.get('end',timezone.localdate())
        start = form.validated_data.get('start',end-timedelta(days=6))
        require(start <= end and (end-start).days <= 366,'Choose a range of up to one year.')
        scope = dict(restaurant=request.user.restaurant)
        payments = m.Payment.objects.filter(**scope,created_at__date__range=(start,end))
        completed = m.Order.objects.filter(**scope,status='SETTLED',updated_at__date__range=(start,end))
        methods, daily = defaultdict(Decimal), defaultdict(Decimal)
        for date,method,amount in payments.values_list('created_at','method','amount'):
            methods[method] += amount
            daily[date.date().isoformat()] += amount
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
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
        return Response({'status':'ok','database':'postgresql'})
