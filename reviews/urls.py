from django.urls import path
from . import views

app_name = 'reviews'
urlpatterns = [
    path('', views.top_rated, name='top_rated'),
    path('my/', views.customer_list, name='customer_list'),
    path('booking/<int:pk>/write/', views.write, name='write'),
    path('booking/<int:pk>/delete/', views.remove, name='delete'),
    path('provider/', views.provider_list, name='provider_list'),
    path('booking/<int:pk>/respond/', views.respond, name='respond'),
    path('moderation/', views.moderation, name='moderation'),
    path('booking/<int:pk>/moderate/', views.moderate, name='moderate'),
    path('service/<int:pk>/', views.service_reviews, name='service_reviews'),
    path('garage/<int:pk>/', views.garage_reviews, name='garage_reviews'),
]
