from django.urls import path

from . import views

urlpatterns = [
    path("bat-dau/<slug:ma>/", views.bat_dau, name="thuc_hanh_bat_dau"),
    path("ket-thuc/", views.ket_thuc, name="thuc_hanh_ket_thuc"),
]
