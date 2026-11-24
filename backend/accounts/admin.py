from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Restaurant


@admin.register(User)
class StaffAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (('Restaurant assignment', {'fields':('restaurant','role')}),)
    add_fieldsets = UserAdmin.add_fieldsets + (('Restaurant assignment', {'fields':('restaurant','role')}),)


admin.site.register(Restaurant)
