from django.urls import path
from . import views
app_name='adminanalytics'
urlpatterns=[
    path('',views.dashboard,name='dashboard'),
    path('reports/<str:kind>/',views.export,name='export'),
    path('transactions/',views.transactions,name='transactions'),
    path('users/',views.users,name='users'),
    path('users/<int:pk>/',views.user_detail,name='user_detail'),
    path('users/<int:pk>/status/',views.account_action,name='account_action'),
]
