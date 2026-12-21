from django.urls import path, re_path
from . import views, views_shop

app_name = 'clinic'

urlpatterns = [
    path('', views.HomeView.as_view(), name='home'),

    # Services — используем re_path для regex
    path('services/', views.ServiceListView.as_view(), name='service_list'),
    re_path(r'^services/(?P<pk>\d+)/$', views.ServiceDetailView.as_view(), name='service_detail'),

    # Doctors
    path('doctors/', views.DoctorListView.as_view(), name='doctor_list'),
    re_path(r'^doctors/(?P<pk>\d+)/$', views.DoctorDetailView.as_view(), name='doctor_detail'),

    # Client cabinet
    path('cabinet/', views.ClientCabinetView.as_view(), name='client_cabinet'),
    path('appointment/create/', views.AppointmentCreateView.as_view(), name='appointment_create'),
    re_path(r'^appointment/(?P<pk>\d+)/cancel/$', views.AppointmentCancelView.as_view(), name='appointment_cancel'),

    # Doctor cabinet
    path('doctor/cabinet/', views.DoctorCabinetView.as_view(), name='doctor_cabinet'),
    re_path(r'^doctor/patient/(?P<pk>\d+)/$', views.PatientDetailView.as_view(), name='patient_detail'),

    # Admin views
    path('admin-panel/appointments/', views.AppointmentListAdminView.as_view(), name='admin_appointments'),
    path('admin-panel/statistics/', views.StatisticsView.as_view(), name='statistics'),
    re_path(r'^admin-panel/appointment/(?P<pk>\d+)/edit/$', views.AppointmentUpdateView.as_view(), name='appointment_edit'),
    re_path(r'^admin-panel/appointment/(?P<pk>\d+)/delete/$', views.AppointmentDeleteView.as_view(), name='appointment_delete'),

    # Корзина, оплата, заказы
    path('cart/', views_shop.CartView.as_view(), name='cart'),
    re_path(r'^cart/add/(?P<pk>\d+)/$', views_shop.CartAddView.as_view(), name='cart_add'),
    re_path(r'^cart/update/(?P<pk>\d+)/$', views_shop.CartUpdateView.as_view(), name='cart_update'),
    re_path(r'^cart/remove/(?P<pk>\d+)/$', views_shop.CartRemoveView.as_view(), name='cart_remove'),
    path('cart/promo/', views_shop.CartPromoView.as_view(), name='cart_promo'),
    path('cart/checkout/', views_shop.CheckoutView.as_view(), name='checkout'),
    re_path(r'^orders/(?P<pk>\d+)/$', views_shop.OrderDetailView.as_view(), name='order_detail'),

    # Public pages
    path('promos/', views.PromoListView.as_view(), name='promo_list'),
    path('reviews/', views.ReviewListView.as_view(), name='reviews'),
    path('reviews/add/', views.ReviewCreateView.as_view(), name='review_create'),

    # API integrations
    path('api/weather/', views.WeatherAPIView.as_view(), name='weather'),
    path('api/exchange/', views.ExchangeAPIView.as_view(), name='exchange'),
    path('api/services/', views.ServiceJSONAPIView.as_view(), name='api_services'),
    path('html-demo/', views.html_demo_view, name='html_demo'),
    path('async-demo/', views.async_demo_view, name='async_demo'),
]
