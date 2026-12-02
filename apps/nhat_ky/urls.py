from django.urls import path

from . import views

urlpatterns = [
    path("", views.nhat_ky_ds, name="nhat_ky_ds"),
    path("kiem-tra/", views.kiem_tra, name="nhat_ky_kiem_tra"),
]
