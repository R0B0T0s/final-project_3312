from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("signup/", views.signup, name="signup"),
    path("notices/", views.notices, name="notices"),
    path("users/<int:pk>/report/", views.report_user, name="report_user"),
    path("reports/", views.report_queue, name="report_queue"),
    path("reports/<int:pk>/suspend/", views.suspend_user, name="suspend_user"),
    path("reports/<int:pk>/dismiss/", views.dismiss_reports, name="dismiss_reports"),
    path("suspended/", views.suspended_users, name="suspended_users"),
    path("suspended/<int:pk>/lift/", views.lift_suspension, name="lift_suspension"),
]
