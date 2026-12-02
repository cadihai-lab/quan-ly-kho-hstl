from django.urls import path

from . import views

urlpatterns = [
    path("", views.don_vi_ds, name="don_vi_ds"),
    path("them/", views.don_vi_them, name="don_vi_them"),
    path("<int:pk>/sua/", views.don_vi_sua, name="don_vi_sua"),
]
