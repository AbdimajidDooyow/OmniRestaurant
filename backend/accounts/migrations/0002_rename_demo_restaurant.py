from django.db import migrations


def rename_demo_restaurant(apps, schema_editor):
    restaurant = apps.get_model('accounts', 'Restaurant')
    user = apps.get_model('accounts', 'User')
    database = schema_editor.connection.alias
    demo = restaurant.objects.using(database).filter(name='The Juniper Room').first()
    if demo is None:
        return

    roles = ('host', 'waiter', 'kitchen', 'cashier', 'manager')
    expected = {(f'demo.{role}', role) for role in roles}
    staff = user.objects.using(database).filter(restaurant_id=demo.pk, username__in=[name for name, _ in expected])
    if set(staff.values_list('username', 'role')) != expected:
        return

    demo.name = 'OmniRestaurant'
    demo.save(using=database, update_fields=['name'])


class Migration(migrations.Migration):
    dependencies = [('accounts', '0001_initial')]
    operations = [migrations.RunPython(rename_demo_restaurant, migrations.RunPython.noop)]
