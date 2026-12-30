from django.urls import path

from . import views

urlpatterns = [
    path("", views.bang_ds, name="danh_muc_ds"),
    path("them/", views.bang_them, name="danh_muc_them"),
    path("mau.xlsx", views.tep_mau, name="danh_muc_tep_mau"),
    path("<int:pk>/", views.bang_chi_tiet, name="danh_muc_chi_tiet"),
    path("<int:pk>/sua/", views.bang_sua, name="danh_muc_sua"),
    path("<int:pk>/sua-doi/", views.bang_sua_doi, name="danh_muc_sua_doi"),
    path("<int:pk>/them-dong/", views.loai_them, name="danh_muc_loai_them"),
    path("<int:pk>/nhap-tep/", views.bang_nhap_tep, name="danh_muc_nhap_tep"),
    path("<int:pk>/ghi-nhan-ban-hanh/", views.bang_ghi_nhan, name="danh_muc_ghi_nhan"),
    path("<int:pk>/xuat-csv/", views.bang_xuat_csv, name="danh_muc_xuat_csv"),
    path("<int:pk>/quyet-dinh.pdf", views.bang_tep, name="danh_muc_tep"),
    path("dong/<int:pk>/sua/", views.loai_sua, name="danh_muc_loai_sua"),
    path("nhom/<int:pk>/sua/", views.nhom_sua, name="danh_muc_nhom_sua"),
    path("dong/<int:pk>/bo/", views.loai_bo, name="danh_muc_loai_bo"),
]
