from datetime import timedelta
from decimal import Decimal
from os import environ
from uuid import uuid4
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from accounts.models import Restaurant, User
from operations import models as m
from operations.services import execute, audit


class Command(BaseCommand):
    help = 'Create the fictional OmniRestaurant demonstration once.'

    @transaction.atomic
    def handle(self, *args, **kwargs):
        if m.AuditLog.objects.filter(action='seed-demo-v1').exists():
            self.stdout.write('Demo already initialized.')
            return
        venue, _ = Restaurant.objects.get_or_create(name='OmniRestaurant')
        venue = Restaurant.objects.select_for_update().get(pk=venue.pk)
        if m.AuditLog.objects.filter(restaurant=venue, action='seed-demo-v1').exists():
            return
        password = environ.get('OMNI_DEMO_PASSWORD')
        requires_custom_password = getattr(settings, 'REQUIRE_CUSTOM_DEMO_PASSWORD', False)
        if requires_custom_password and not password:
            raise CommandError('Set OMNI_DEMO_PASSWORD before seeding production.')
        if password:
            try:
                validate_password(password)
            except ValidationError as exc:
                raise CommandError(' '.join(exc.messages)) from exc
        else:
            password = 'OmniDemo2026!'
        Restaurant.objects.get_or_create(name='Harbor Kitchen')
        staff = {}
        for role, _ in User.ROLES:
            username = f'demo.{role}'
            if User.objects.filter(username=username).exists():
                raise CommandError(f'Account {username} already exists.')
            staff[role] = User.objects.create_user(username,password=password,restaurant=venue,role=role,is_staff=(role=='manager'))
        manager = staff['manager']
        def add(model, **values):
            return model.objects.create(restaurant=venue,**values)
        def act(action, **values):
            return execute(manager,action,values)
        tables = [add(m.Table,name=f'T{i:02}',capacity=[4,2,6,4][(i-1)%4],zone=['Main dining','Terrace','Counter'][(i-1)//4]) for i in range(1,13)]
        menus = {
            'Small plates':['Whipped feta','Burrata & peach','Roasted carrots','Herb flatbread','Crispy cauliflower'],
            'From the grill':['Sumac chicken','Grilled sea bass','Rosemary lamb','Mushroom skewers','Harissa prawns'],
            'Bowls & salads':['Green goddess bowl','Tahini grain bowl','Fattoush','Lentil tabbouleh','Roasted beet salad'],
            'Desserts':['Honey panna cotta','Orange blossom cake','Date pudding','Pistachio tart','Lemon sorbet'],
            'Drinks':['Mint lemonade','Hibiscus cooler','Cold brew','Ginger spritz','Sparkling lime']}
        ingredients = [add(m.Ingredient,name=n,unit='portion',stock=500,low_threshold=25)
                       for n in ['Small plate garnish','Grill seasoning','Salad greens','Dessert garnish','Drink base']]
        add(m.Ingredient,name='Fresh mint',unit='bunch',stock=3,low_threshold=5)
        options = [add(m.Modifier,name=n,price=p) for n,p in [('Extra herbs',1),('Extra sauce',2),('Double serving',4)]]
        items = []
        for j,(category,dishes) in enumerate(menus.items()):
            cat = add(m.MenuCategory,name=category)
            for i,dish in enumerate(dishes):
                item = add(m.MenuItem,name=dish,category=cat,price=Decimal(['8','19','12','7','5'][j])+i+Decimal('0.50'))
                items.append(item)
                add(m.RecipeIngredient,item=item,ingredient=ingredients[j],quantity=1)
                add(m.MenuItemModifier,item=item,modifier=options[2 if j>=3 else i%2])
        now = timezone.now()
        names = ['Mira Vale','Sam Linden','Nia Brook','Kit Rowan','Emil West','Ada Finch','Tess Arden']
        for index in range(14):
            historical = index < 8
            table = tables[0 if historical else index-8]
            visit = act('seat',table=table.pk,guest=names[index%7],party=2)
            order = act('cart',session=visit.pk,lines=[{'item':items[index%25].pk,'quantity':2},{'item':items[(index+8)%25].pk,'quantity':1}])
            stages = ['confirm','prepare','ready','serve']
            for stage in stages[:4 if historical else min(index-8,4)]:
                act(stage,order=order.pk)
            if historical or index==13:
                act('split',order=order.pk,mode='full')
            if historical:
                bill = order.bill_set.get()
                payment = act('pay',bill=bill.pk,amount=bill.total,method=['cash','card','mobile'][index%3],reference=uuid4())
                day = now-timedelta(days=index%7)
                for model, pk in [(m.Payment,payment.pk),(m.Order,order.pk),(m.GuestSession,visit.pk),(m.Bill,bill.pk)]:
                    model.objects.filter(pk=pk).update(created_at=day,updated_at=day)
                for model in [m.OrderLine,m.StockMovement,m.KitchenTicket]:
                    model.objects.filter(order=order).update(created_at=day,updated_at=day)
                m.KitchenTicket.objects.filter(order=order).update(started_at=day,ready_at=day)
                m.BillLine.objects.filter(bill=bill).update(created_at=day,updated_at=day)
        for i in range(4):
            start = now + timedelta(minutes=60*i-5)
            res = act('reserve',table=tables[7+i].pk,guest=names[i],party=2,start=start,end=start+timedelta(hours=1))
            if i != 2:
                act('accept',reservation=res.pk)
        audit(manager,'seed-demo-v1',venue)
        self.stdout.write('Demo restaurant, five accounts and service history created.')
