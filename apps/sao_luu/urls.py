from django.urls import path

from . import views

urlpatterns = [
    path("", views.trang, name="sao_luu"),
    path("tai/<str:ma>/", views.tai, name="sao_luu_tai"),
]
