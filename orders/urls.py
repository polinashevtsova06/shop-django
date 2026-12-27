from django.urls import path
from . import views

app_name = "orders"

urlpatterns = [
    path("", views.order_list, name="list"),
    path("create/", views.order_create, name="create"),
    path("manage/", views.manager_orders, name="manage"),
    path("<int:pk>/", views.order_detail, name="detail"),
    path("<int:pk>/status/", views.order_change_status, name="change_status"),
]
