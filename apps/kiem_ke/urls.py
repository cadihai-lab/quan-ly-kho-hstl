from django.urls import path

from . import views as v

urlpatterns = [
    path("", v.dot_ds, name="kiem_ke_ds"),
    path("them/", v.dot_them, name="kiem_ke_them"),
    path("<int:pk>/", v.dot_chi_tiet, name="kiem_ke_chi_tiet"),
    path("<int:pk>/hop/<int:hk>/", v.hop_kiem, name="kiem_ke_hop"),
    path("<int:pk>/ket-thuc/", v.dot_ket_thuc, name="kiem_ke_ket_thuc"),
    path("<int:pk>/dung/", v.dot_dung, name="kiem_ke_dung"),
    path("<int:pk>/bien-ban/", v.bien_ban, name="kiem_ke_bien_ban"),
]
