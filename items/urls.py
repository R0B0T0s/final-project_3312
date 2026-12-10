from django.urls import path

from . import views

app_name = "items"

urlpatterns = [
    path("items/new/", views.item_create, name="create"),
    path("items/mine/", views.my_posts, name="my_posts"),
]
