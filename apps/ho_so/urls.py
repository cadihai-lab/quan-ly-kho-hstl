from django.urls import path

from . import views as v

urlpatterns = [
    path("", v.ho_so_ds, name="ho_so_ds"),
    path("nhan-qr/", v.ho_so_nhan_qr, name="ho_so_nhan_qr"),
    path("<int:pk>/", v.ho_so_chi_tiet, name="ho_so_chi_tiet"),
    path("<int:pk>/sua/", v.ho_so_sua, name="ho_so_sua"),
    path("<int:pk>/huy-nhap/", v.ho_so_huy_nhap, name="ho_so_huy_nhap"),
    path("<int:pk>/noi-dat/", v.ho_so_doi_noi_dat, name="ho_so_doi_noi_dat"),
    path("phong/", v.phong_ds, name="phong_ds"),
    path("phong/<int:pk>/sua/", v.phong_sua, name="phong_sua"),
    path("nop-luu/", v.dot_nop_luu_ds, name="dot_nop_luu_ds"),
    path("nop-luu/them/", v.dot_nop_luu_them, name="dot_nop_luu_them"),
    path("nop-luu/<int:pk>/", v.dot_nop_luu_chi_tiet, name="dot_nop_luu_chi_tiet"),
    path("nop-luu/<int:pk>/them-ho-so/", v.dot_ho_so_them, name="dot_ho_so_them"),
    path("nop-luu/<int:pk>/nhap-tep/", v.dot_nhap_tep, name="dot_nhap_tep"),
    path("nop-luu/<int:pk>/gui/", v.dot_gui, name="dot_gui"),
    path("nop-luu/<int:pk>/tra-lai/", v.dot_tra_lai, name="dot_tra_lai"),
    path("nop-luu/<int:pk>/tiep-nhan/", v.dot_tiep_nhan, name="dot_tiep_nhan"),
    path("nop-luu/<int:pk>/ban-quet/", v.dot_ban_quet, name="dot_ban_quet"),
    path("nop-luu/<int:pk>/ban-quet.pdf", v.dot_ban_quet_xem, name="dot_ban_quet_xem"),
    path("nop-luu/<int:pk>/in/<str:mau>/", v.dot_in, name="dot_in"),
    path("nhap-kho/", v.nhap_kho_ds, name="nhap_kho_ds"),
    path("nhap-kho/them/", v.nhap_kho_them, name="nhap_kho_them"),
    path("nhap-kho/so-m10/", v.so_m10, name="so_m10"),
    path("nhap-kho/<int:pk>/", v.nhap_kho_chi_tiet, name="nhap_kho_chi_tiet"),
    path("nhap-kho/<int:pk>/xac-nhan/", v.nhap_kho_xac_nhan, name="nhap_kho_xac_nhan"),
    path("nhap-kho/<int:pk>/ban-quet/", v.nhap_kho_ban_quet, name="nhap_kho_ban_quet"),
    path("nhap-kho/<int:pk>/ban-quet.pdf", v.nhap_kho_ban_quet_xem, name="nhap_kho_ban_quet_xem"),
    path("nhap-kho/<int:pk>/in/<str:mau>/", v.nhap_kho_in, name="nhap_kho_in"),
    path("du-lieu-cu/", v.du_lieu_cu, name="du_lieu_cu"),
]
