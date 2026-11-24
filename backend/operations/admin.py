from django.contrib import admin
from .api import RESOURCES


class OperationsAdmin(admin.ModelAdmin):
    def has_module_permission(self, request):
        return request.user.is_active and request.user.is_staff and (
            request.user.is_superuser or (request.user.role == 'manager' and bool(request.user.restaurant_id)))

    def has_view_permission(self, request, obj=None):
        if request.user.is_superuser:
            return True
        return self.has_module_permission(request) and (obj is None or obj.restaurant_id == request.user.restaurant_id)

    def get_queryset(self, request):
        rows = super().get_queryset(request)
        return rows if request.user.is_superuser else rows.filter(restaurant=request.user.restaurant)

    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False


for _,model,*_ in RESOURCES:
    admin.site.register(model, OperationsAdmin)
