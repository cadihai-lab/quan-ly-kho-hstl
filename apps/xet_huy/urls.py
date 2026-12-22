from django.urls import path

from . import views as v

urlpatterns = [
    path("het-han/", v.het_han, name="het_han"),
    path("", v.dot_ds, name="dot_xet_huy_ds"),
    path("hoi-dong/", v.hoi_dong_ds, name="hoi_dong_xet_huy_ds"),
    path("hoi-dong/<int:pk>/thanh-vien/<int:tv_id>/", v.hoi_dong_y_kien, name="hoi_dong_xet_huy_y_kien"),
    path("hoi-dong/<int:pk>/tong-hop/", v.hoi_dong_tong_hop, name="hoi_dong_xet_huy_tong_hop"),
    path("them/", v.dot_them, name="dot_xet_huy_them"),
    path("<int:pk>/", v.dot_chi_tiet, name="dot_xet_huy_chi_tiet"),
    path("<int:pk>/sua/", v.dot_sua, name="dot_xet_huy_sua"),
    path("<int:pk>/them-ho-so/", v.dot_them_ho_so, name="dot_xet_huy_them_ho_so"),
    path("<int:pk>/bo-ra/<int:dong_id>/", v.dong_bo_ra, name="dot_xet_huy_bo_ra"),
    path("<int:pk>/trinh/", v.dot_trinh, name="dot_xet_huy_trinh"),
    path("<int:pk>/hoi-dong/", v.hoi_dong_luu, name="dot_xet_huy_hoi_dong"),
    path("<int:pk>/thanh-vien/", v.thanh_vien_them, name="dot_xet_huy_thanh_vien"),
    path("<int:pk>/thanh-vien/<int:tv_id>/bo/", v.thanh_vien_bo, name="dot_xet_huy_thanh_vien_bo"),
    path("<int:pk>/thanh-vien/<int:tv_id>/gan/", v.thanh_vien_gan, name="dot_xet_huy_thanh_vien_gan"),
    path("<int:pk>/y-kien/", v.y_kien_luu, name="dot_xet_huy_y_kien"),
    path("<int:pk>/ket-qua-hop/", v.ket_qua_hop, name="dot_xet_huy_ket_qua_hop"),
    path("<int:pk>/tham-dinh/", v.tham_dinh_luu, name="dot_xet_huy_tham_dinh"),
    path("<int:pk>/quyet-dinh/", v.quyet_dinh, name="dot_xet_huy_quyet_dinh"),
    path("<int:pk>/ban-giao/", v.ban_giao, name="dot_xet_huy_ban_giao"),
    path("<int:pk>/da-huy/", v.da_huy, name="dot_xet_huy_da_huy"),
    path("<int:pk>/dung/", v.dot_dung, name="dot_xet_huy_dung"),
    path("<int:pk>/tep/", v.tep_tai_len, name="dot_xet_huy_tep"),
    path("<int:pk>/tep/<int:tep_id>.pdf", v.tep_xem, name="dot_xet_huy_tep_xem"),
    path("<int:pk>/in/<str:mau>/", v.dot_in, name="dot_xet_huy_in"),
]
