from django.urls import path

from . import views

urlpatterns = [
    path("", views.kho_ds, name="kho_ds"),
    path("vi-tri/them/", views.vi_tri_them, name="vi_tri_them"),
    path("vi-tri/<int:pk>/", views.vi_tri_chi_tiet, name="vi_tri_chi_tiet"),
    path("vi-tri/<int:pk>/sua/", views.vi_tri_sua, name="vi_tri_sua"),
    path("vi-tri/<int:pk>/nhan-qr/", views.vi_tri_nhan_qr, name="vi_tri_nhan_qr"),
    path("hop/", views.hop_ds, name="hop_ds"),
    path("hop/them/", views.hop_them, name="hop_them"),
    path("hop/nhan/", views.hop_nhan, name="hop_nhan"),
    path("hop/<int:pk>/", views.hop_chi_tiet, name="hop_chi_tiet"),
    path("hop/<int:pk>/sua/", views.hop_sua, name="hop_sua"),
    path("hop/<int:pk>/di-chuyen/", views.hop_di_chuyen, name="hop_di_chuyen"),
]
