from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path("dang-nhap/", views.DangNhapView.as_view(), name="dang_nhap"),
    path("dang-xuat/", LogoutView.as_view(), name="dang_xuat"),
    path("doi-mat-khau/", views.doi_mat_khau, name="doi_mat_khau"),
    path("nguoi-dung/", views.nguoi_dung_ds, name="nguoi_dung_ds"),
    path("nguoi-dung/them/", views.nguoi_dung_them, name="nguoi_dung_them"),
    path("nguoi-dung/<int:pk>/", views.nguoi_dung_chi_tiet, name="nguoi_dung_chi_tiet"),
    path("nguoi-dung/<int:pk>/sua/", views.nguoi_dung_sua, name="nguoi_dung_sua"),
    path("nguoi-dung/<int:pk>/khoa/", views.nguoi_dung_khoa, name="nguoi_dung_khoa"),
    path("nguoi-dung/<int:pk>/dat-lai-mat-khau/", views.nguoi_dung_dat_lai_mat_khau, name="nguoi_dung_dat_lai_mat_khau"),
    path("nguoi-dung/<int:pk>/phan-cong/", views.phan_cong_them, name="phan_cong_them"),
    path("phan-cong/<int:pk>/ket-thuc/", views.phan_cong_ket_thuc, name="phan_cong_ket_thuc"),
    path("vai-tro/", views.vai_tro_ds, name="vai_tro_ds"),
    path("vai-tro/<int:pk>/sua/", views.vai_tro_sua, name="vai_tro_sua"),
]
