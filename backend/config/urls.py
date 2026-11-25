from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenBlacklistView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from operations import api

router = DefaultRouter()
api.register(router)
routes = [
    path('table-availability/', api.TableAvailability.as_view()),
    path('health/',api.Health.as_view()), path('auth/login/',TokenObtainPairView.as_view()),
    path('auth/refresh/',TokenRefreshView.as_view()), path('auth/logout/',TokenBlacklistView.as_view()),
    path('auth/me/',api.Me.as_view()), path('settings/',api.Settings.as_view()),
    path('reports/',api.Reports.as_view()), path('schema/',SpectacularAPIView.as_view(),name='schema'),
    path('docs/',SpectacularSwaggerView.as_view(url_name='schema')),
]
for command, (role, form) in api.ACTIONS.items():
    view = type(command.title()+'Action',(api.Action,),{'command':command,'roles':{role},'serializer_class':form})
    routes.append(path('actions/'+command+'/',view.as_view(),name=command))
urlpatterns = [path('admin/',admin.site.urls),path('api/v1/',include(routes+router.urls))]
