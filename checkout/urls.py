from django.urls import path
from . import views

app_name = 'payments'
urlpatterns = [
    path('', views.history, name='history'),
    path('booking/<int:pk>/', views.checkout_page, name='checkout'),
    path('booking/<int:pk>/start/', views.start, name='start'),
    path('booking/<int:pk>/verify/', views.verify, name='verify'),
    path('booking/<int:pk>/refresh/', views.refresh, name='refresh'),
    path('booking/<int:pk>/invoice/', views.invoice_download, name='invoice'),
    path('webhook/', views.webhook, name='webhook'),
]
