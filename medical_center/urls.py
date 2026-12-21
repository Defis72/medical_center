from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('clinic.urls', namespace='clinic')),
    path('pages/', include('pages.urls', namespace='pages')),
    path('accounts/', include('accounts.urls', namespace='accounts')),
    # Загруженные фото (врачи, новости, сотрудники). Для учебного проекта отдаём средствами Django
    # и при DEBUG=False; в большом проекте это делает nginx/S3.
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
]
