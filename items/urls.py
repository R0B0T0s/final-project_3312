from django.urls import path

from . import views

urlpatterns = [
    # Placeholder browse page; becomes the public listing in Phase 5.
    path("", views.home, name="home"),
]
