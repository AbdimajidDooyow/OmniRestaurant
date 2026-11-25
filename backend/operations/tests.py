from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone as utc_timezone
from decimal import Decimal
from io import StringIO
from threading import Barrier
from uuid import uuid4

from django.core.management import call_command
from django.db import connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Restaurant, User
from . import models as m


class WorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_demo',stdout=StringIO())
        cls.venue = Restaurant.objects.get(name='The Juniper Room')
        cls.other = Restaurant.objects.get(name='Harbor Kitchen')
        cls.table = m.Table.objects.create(restaurant=cls.venue,capacity=6,name='Test terrace')
        cls.item = m.MenuItem.objects.first()
        cls.option = cls.item.menuitemmodifier_set.first().modifier
        cls.recipe = cls.item.recipeingredient_set.first()

    def staff(self, role):
        client = APIClient()
        client.force_authenticate(User.objects.get(username='demo.'+role))
        return client

    def act(self, role, action, status=200, **data):
        r = self.staff(role).post('/api/v1/actions/'+action+'/',data,format='json')
        self.assertEqual(r.status_code,status,r.data)
        return r.data.get('id')

    def draft(self):
        visit = self.act('host','seat',table=self.table.pk,guest='Robin',party=2)
        return self.act('waiter','cart',session=visit,lines=[dict(item=self.item.pk,quantity=2,modifiers=[self.option.pk],notes='Sauce apart')])

    def complete(self,order):
        for role,cmd in [('waiter','confirm'),('kitchen','prepare'),('kitchen','ready'),('waiter','serve')]:
            self.act(role,cmd,order=order)

    def test_role_handoffs_equal_split_and_partial_payment(self):
        start=timezone.now()-timedelta(minutes=1)
        res=self.act('host','reserve',table=self.table.pk,guest='Robin',party=2,start=start,end=start+timedelta(hours=1))
        self.assertEqual(self.table.status,'RESERVED')
        self.act('host','accept',reservation=res)
        session=self.act('host','seat',reservation=res)
        self.act('host','seat',status=400,reservation=res)
        self.assertEqual(self.table.status,'OCCUPIED')
        order=self.act('waiter','cart',session=session,lines=[dict(item=self.item.pk,quantity=2,modifiers=[self.option.pk])])
        self.act('waiter','serve',status=400,order=order)
        self.assertFalse(m.KitchenTicket.objects.filter(order=order).exists())
        stock=self.recipe.ingredient.stock
        self.complete(order)
        self.act('waiter','confirm',status=400,order=order)
        self.assertEqual(self.recipe.ingredient.stock-m.Ingredient.objects.get(pk=self.recipe.ingredient_id).stock,self.recipe.quantity*2)
        self.assertEqual(m.StockMovement.objects.filter(order=order).count(),1)
        self.act('cashier','split',order=order,mode='equal',count=3,discount_type='percent',discount='10')
        self.act('cashier','split',status=400,order=order,mode='full')
        bills=list(m.Bill.objects.filter(order=order))
        subtotal=2*(self.item.price+self.option.price)
        self.assertEqual(sum(b.subtotal for b in bills),subtotal)
        self.assertEqual(sum(b.total for b in bills), (subtotal*Decimal('0.9')*Decimal('1.05')).quantize(Decimal('0.01')))
        baseline=self.staff('manager').get('/api/v1/reports/').data
        ref=str(uuid4())
        self.act('cashier','pay',bill=bills[0].pk,amount='0.01',method='cash',reference=ref)
        partial_report = self.staff('manager').get('/api/v1/reports/').data
        self.assertEqual(partial_report['revenue'], baseline['revenue'] + Decimal('0.01'))
        self.assertEqual(partial_report['completed'], baseline['completed'])
        self.assertEqual(m.Bill.objects.get(pk=bills[0].pk).status,'PARTIALLY_PAID')
        self.act('cashier','pay',bill=bills[0].pk,amount='0.01',method='cash',reference=ref)
        for b in bills:
            self.assertEqual(self.table.status,'OCCUPIED')
            b.refresh_from_db()
            self.act('cashier','pay',bill=b.pk,amount=b.total-b.paid,method='card',reference=str(uuid4()))
        self.act('cashier','pay',status=400,bill=b.pk,amount='0.01',method='cash',reference=str(uuid4()))
        self.assertEqual(self.table.status,'AVAILABLE')
        after=self.staff('manager').get('/api/v1/reports/').data
        self.assertEqual(after['revenue']-baseline['revenue'],sum(b.total for b in bills))
        self.assertEqual(after['completed'],baseline['completed']+1)

    def test_inventory_failure_rolls_back_and_draft_can_change(self):
        order=self.draft()
        m.Ingredient.objects.filter(pk=self.recipe.ingredient_id).update(stock=0)
        self.act('waiter','confirm',status=400,order=order)
        self.assertEqual(m.Order.objects.get(pk=order).status,'DRAFT')
        self.assertFalse(m.StockMovement.objects.filter(order=order).exists())
        self.act('waiter','cart',order=order,lines=[dict(item=self.item.pk,quantity=1,notes='No garnish')])
        self.assertEqual(m.OrderLine.objects.get(order=order).quantity,1)

    def test_item_split_and_multiple_orders_release(self):
        order=self.draft()
        session=m.Order.objects.get(pk=order).session_id
        other=self.act('waiter','cart',session=session,lines=[dict(item=self.item.pk,quantity=3)])
        self.act('waiter','cart',order=order,lines=[dict(item=self.item.pk,quantity=1),dict(item=self.item.pk,quantity=2)])
        self.complete(order)
        ids=list(m.OrderLine.objects.filter(order=order).values_list('pk',flat=True))
        self.act('cashier','split',status=400,order=order,mode='items',groups=[[ids[0]],[ids[0]]])
        self.act('cashier','split',order=order,mode='items',groups=[[i] for i in ids],discount='1.00')
        for b in m.Bill.objects.filter(order=order):
            self.assertEqual(b.subtotal,b.billline_set.get().amount)
            self.act('cashier','pay',bill=b.pk,amount=b.total,reference=str(uuid4()),method='mobile')
        self.assertEqual(self.table.status,'OCCUPIED')
        self.complete(other)
        self.act('cashier','split',order=other,mode='full',discount_type='percent',discount=100)
        self.assertEqual(self.table.status,'AVAILABLE')

    def test_roles_and_foreign_keys(self):
        order=self.draft()
        self.act('host','confirm',status=403,order=order)
        self.assertEqual(self.staff('kitchen').get('/api/v1/orders/').status_code,403)
        foreign=m.Table.objects.create(restaurant=self.other,name='Secret',capacity=4)
        self.assertEqual(self.staff('manager').get(f'/api/v1/tables/{foreign.pk}/').status_code,404)
        self.act('host','seat',status=404,guest='Robin',party=1,table=foreign.pk)
        cat=m.MenuCategory.objects.create(restaurant=self.other,name='Other category')
        resp=self.staff('manager').post('/api/v1/items/',dict(category=cat.pk,name='Tea',price='3'),format='json')
        self.assertEqual(resp.status_code,400)
        self.assertEqual(APIClient().get('/api/v1/tables/').status_code,401)

    def test_capacity_overlap_and_future_bookings(self):
        start=timezone.now()+timedelta(days=1)
        booking=dict(table=self.table.pk,guest='Ari',party=3,start=start,end=start+timedelta(hours=2))
        self.act('host','reserve',status=400,**{**booking,'party':7})
        res=self.act('host','reserve',**booking)
        self.act('host','reserve',status=400,**booking)
        self.assertEqual(self.table.status,'AVAILABLE')
        self.act('host','cancel',reservation=res)
        self.act('host','reserve',**booking)
        self.draft()
        self.act('host','seat',status=400,table=self.table.pk,guest='Kim',party=1)

    def test_pagination_search_and_filters(self):
        for i in range(55):
            m.Table.objects.create(restaurant=self.venue,name=f'Balcony {i}',capacity=4)
        client=self.staff('host')
        data=client.get('/api/v1/tables/?search=Balcony').data
        self.assertEqual(data['count'],55)
        self.assertEqual(len(data['results']),50)
        self.assertEqual(len(client.get('/api/v1/tables/?search=Balcony&page=2').data['results']),5)
        self.assertTrue(all(r['status']=='CONFIRMED' for r in client.get('/api/v1/reservations/?status=CONFIRMED').data['results']))

    def test_catalog_and_admin_scope(self):
        client = self.staff('manager')
        def create(resource, **fields):
            response = client.post('/api/v1/'+resource+'/',fields,format='json')
            self.assertEqual(response.status_code,201,response.data)
            return response.data['id']
        category = create('categories', name='Seasonal')
        item = create('items', name='Apricot pilaf', category=category, price='12.20')
        option = create('modifiers', name='Add apricot', price='1.25')
        link_id=create('options', item=item, modifier=option)
        self.assertEqual(client.delete(f'/api/v1/options/{link_id}/').status_code,204)
        self.assertEqual(client.delete(f'/api/v1/categories/{category}/').status_code,400)
        ingredient = create('ingredients', name='Apricot', unit='piece', stock=20, low_threshold=2)
        create('recipes', item=item, ingredient=ingredient, quantity='0.50')
        self.assertEqual(client.patch(f'/api/v1/items/{item}/',{'available':False},format='json').status_code,200)
        self.assertEqual(client.patch('/api/v1/settings/',{'name':'Juniper','tax_rate':'7.25'},format='json').status_code,200)
        self.assertEqual(self.staff('manager').get('/api/v1/auth/me/').data['tax_rate'],Decimal('7.25'))
        self.assertEqual(APIClient().get('/admin/', follow=True).status_code,200)
        manager=User.objects.get(username='demo.manager')
        client.force_login(manager)
        foreign=m.Table.objects.create(restaurant=self.other,name='Other room',capacity=4)
        response=client.get('/admin/operations/table/')
        self.assertEqual(response.status_code,200)
        self.assertNotContains(response,foreign.name)
        self.assertEqual(client.get('/admin/accounts/user/').status_code,403)

    def test_discount_and_payment_limits(self):
        order = self.draft()
        self.complete(order)
        for kind, value in [('fixed','9999'),('percent','101')]:
            self.act('cashier','split',status=400,order=order,mode='full',discount_type=kind,discount=value)
        self.act('cashier','split',order=order,mode='equal',count=5,discount_type='percent',discount='7.25')
        totals = list(m.Bill.objects.filter(order=order).values_list('total',flat=True))
        self.assertLessEqual(max(totals)-min(totals),Decimal('0.01'))
        bill=m.Bill.objects.filter(order=order).first()
        for value in ['0.00',bill.total+1]:
            self.act('cashier','pay',status=400,bill=bill.pk,amount=value,method='card',reference=str(uuid4()))
        self.assertFalse(bill.payment_set.exists())

    def test_mogadishu_report_midnight_and_tenant_scope(self):
        order = self.draft()
        self.complete(order)
        self.act('cashier', 'split', order=order, mode='full')
        bill = m.Bill.objects.get(order=order)
        payment = self.act('cashier', 'pay', bill=bill.pk, amount=bill.total, method='card', reference=str(uuid4()))
        boundary = datetime(2020, 5, 10, 21, tzinfo=utc_timezone.utc)
        m.Payment.objects.filter(pk=payment).update(created_at=boundary)
        m.Order.objects.filter(pk=order).update(updated_at=boundary)
        previous = boundary - timedelta(microseconds=1)
        m.Payment.objects.filter(pk=payment).update(created_at=previous)
        client = self.staff('manager')
        before = client.get('/api/v1/reports/?start=2020-05-10&end=2020-05-10').data
        self.assertEqual(before['daily'], {'2020-05-10': bill.total})
        self.assertEqual(before['completed'], 0)
        m.Payment.objects.filter(pk=payment).update(created_at=boundary)
        after = client.get('/api/v1/reports/?start=2020-05-11&end=2020-05-11').data
        self.assertEqual(after['daily'], {'2020-05-11': bill.total})
        self.assertEqual(after['methods'], {'card': bill.total})
        self.assertEqual(after['completed'], 1)
        self.assertEqual(after['average'], bill.total)
        outsider = APIClient()
        outsider.force_authenticate(User.objects.create_user('other-manager', restaurant=self.other, role='manager'))
        self.assertEqual(outsider.get('/api/v1/reports/?start=2020-05-11&end=2020-05-11').data['revenue'], 0)

    def test_report_validates_both_bounds_and_empty_range(self):
        from .api import BUSINESS_ZONE

        today = timezone.localdate(timezone=BUSINESS_ZONE)
        future = today + timedelta(days=1)
        client = self.staff('manager')
        for params in (
            {'start': future}, {'end': future}, {'start': today, 'end': today - timedelta(days=1)},
            {'start': today - timedelta(days=366), 'end': today}, {'start': 'invalid'},
        ):
            response = client.get('/api/v1/reports/', params)
            self.assertEqual(response.status_code, 400, response.data)
        empty = client.get('/api/v1/reports/', {'start': '2020-01-01', 'end': '2020-01-01'}).data
        self.assertEqual(empty, dict(revenue=0, completed=0, average=0, methods={}, daily={}, popular=[]))

    def test_cash_receipt_and_idempotent_retry_after_settlement(self):
        order = self.draft()
        self.complete(order)
        self.act('cashier', 'split', order=order, mode='full')
        bill = m.Bill.objects.get(order=order)
        details = dict(bill=bill.pk, amount=str(bill.total), method='cash', reference=str(uuid4()))
        self.act('cashier', 'pay', status=400, **details, tendered='0.01')
        self.act('cashier', 'pay', status=400, **{**details, 'method': 'mobile'}, tendered=str(bill.total))
        self.act('cashier', 'pay', status=400, **details, card_number='fictional')
        tendered = bill.total + Decimal('10.25')
        receipt = self.act('cashier', 'pay', **details, tendered=str(tendered))
        self.assertEqual(self.act('cashier', 'pay', **details, tendered=str(tendered)), receipt)
        self.act('cashier', 'pay', status=400, **details, tendered=str(tendered + 1))
        self.assertEqual(bill.payment_set.count(), 1)
        response = self.staff('cashier').get(f'/api/v1/payments/{receipt}/')
        self.assertEqual(response.data['change'], '10.25')
        self.assertEqual(response.data['tendered'], str(tendered))
        self.assertEqual(m.AuditLog.objects.filter(action='pay', target=f'payment #{receipt}').count(), 1)
        self.assertEqual(self.staff('host').get(f'/api/v1/payments/{receipt}/').status_code, 403)
        other = APIClient()
        other.force_authenticate(User.objects.create_user('other-cashier', restaurant=self.other, role='cashier'))
        self.assertEqual(other.get(f'/api/v1/payments/{receipt}/').status_code, 404)

    def test_host_can_release_only_empty_active_visit(self):
        visit = self.act('host','seat',table=self.table.pk,guest='Robin',party=2)
        self.act('waiter','release',status=403,session=visit)
        self.act('host','release',session=visit)
        self.assertEqual(self.table.status, 'AVAILABLE')
        self.act('host','release',status=400,session=visit)
        order = self.draft()
        self.act('host','release',status=400,session=m.Order.objects.get(pk=order).session_id)
        self.assertEqual(self.table.status, 'OCCUPIED')

    def test_catalog_preserves_used_ingredient_units(self):
        response = self.staff('manager').patch(
            f'/api/v1/ingredients/{self.recipe.ingredient_id}/', {'unit': 'different'}, format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_operational_filters_and_staff_visibility(self):
        order = self.draft()
        host = self.staff('host')
        result = host.get('/api/v1/tables/?status=OCCUPIED&search=Test+terrace&page_size=1')
        self.assertEqual(result.data['count'], 1)
        self.assertEqual(result.data['results'][0]['id'], self.table.pk)
        self.assertEqual(host.get('/api/v1/tables/?status=INVALID').status_code, 400)
        foreign = m.Table.objects.create(restaurant=self.other, capacity=2, name='Hidden room')
        for table_id in (foreign.pk, foreign.pk + 500):
            response = host.get(f'/api/v1/reservations/?table={table_id}')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data['count'], 0)
        cashier = self.staff('cashier')
        self.assertEqual(cashier.get(f'/api/v1/orders/{order}/').status_code, 404)
        self.complete(order)
        self.assertEqual(cashier.get(f'/api/v1/orders/{order}/').status_code, 200)
        self.assertEqual(self.staff('kitchen').get(f'/api/v1/tickets/?active=true&order={order}').data['count'], 0)
        self.act('cashier', 'split', order=order, mode='full')
        result = cashier.get(f'/api/v1/bills/?outstanding=true&order={order}').data
        self.assertEqual(result['count'], 1)
        self.assertEqual(result['results'][0]['table_name'], self.table.name)
        self.assertEqual(cashier.get(f'/api/v1/bills/?outstanding=false&order={order}').data['count'], 0)

    def test_audit_tracks_success_and_skips_rolled_back_actions(self):
        order = self.draft()
        self.act('waiter', 'confirm', order=order)
        self.act('waiter', 'confirm', status=400, order=order)
        self.assertEqual(self.staff('waiter').get('/api/v1/audit/').status_code, 403)
        result = self.staff('manager').get(f'/api/v1/audit/?search=confirm+%23{order}&page_size=1')
        self.assertEqual(result.data['count'], 1)
        record = result.data['results'][0]
        self.assertEqual(record['action'], 'confirm')
        self.assertEqual(record['actor'], User.objects.get(username='demo.waiter').pk)

    def test_cart_money_cap_rolls_back_and_expired_booking_cannot_confirm(self):
        order = self.draft()
        initial = list(m.OrderLine.objects.filter(order=order).values_list('id', 'unit_price'))
        m.MenuItem.objects.filter(pk=self.item.pk).update(price='9999999999.99')
        self.act('waiter', 'cart', status=400, order=order, lines=[dict(item=self.item.pk, quantity=2)])
        self.assertEqual(list(m.OrderLine.objects.filter(order=order).values_list('id', 'unit_price')), initial)
        end = timezone.now() - timedelta(hours=1)
        booking = m.Reservation.objects.create(restaurant=self.venue, table=self.table, guest='Ari', party=1,
                                               start=end-timedelta(hours=1), end=end)
        self.act('host', 'accept', status=400, reservation=booking.pk)

    def test_jwt_lifecycle_and_seed_rerun(self):
        count=m.Order.objects.count()
        call_command('seed_demo',stdout=StringIO())
        self.assertEqual(m.Order.objects.count(),count)
        client=APIClient()
        tokens=client.post('/api/v1/auth/login/',dict(username='demo.host',password='JuniperService26!')).data
        client.credentials(HTTP_AUTHORIZATION='Bearer '+tokens['access'])
        self.assertEqual(client.get('/api/v1/auth/me/').data['role'],'host')
        self.assertEqual(client.post('/api/v1/auth/refresh/',{'refresh':tokens['refresh']}).status_code,200)
        self.assertEqual(client.post('/api/v1/auth/logout/',{'refresh':tokens['refresh']}).status_code,200)
        self.assertEqual(client.post('/api/v1/auth/refresh/',{'refresh':tokens['refresh']}).status_code,401)


class ConcurrentPaymentTest(TransactionTestCase):
    def test_concurrent_settlement(self):
        call_command('seed_demo',stdout=StringIO())
        bill=m.Bill.objects.get(status='UNPAID')
        gate=Barrier(2)
        def charge(details):
            amount, reference = details
            try:
                client=APIClient()
                client.force_authenticate(User.objects.get(username='demo.cashier'))
                gate.wait(timeout=10)
                return client.post('/api/v1/actions/pay/',dict(bill=bill.pk,amount=str(amount),reference=reference,method='cash'),format='json').status_code
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as workers:
            partial = Decimal('0.01')
            retry_reference = str(uuid4())
            self.assertEqual(list(workers.map(charge, [(partial, retry_reference)] * 2)), [200, 200])
            remaining = bill.total - partial
            self.assertEqual(sorted(workers.map(charge, [(remaining, str(uuid4())) for _ in range(2)])), [200, 400])
        self.assertEqual(bill.payment_set.count(), 2)
        bill.refresh_from_db()
        self.assertEqual(bill.paid, bill.total)
