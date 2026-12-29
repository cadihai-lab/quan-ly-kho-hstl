from django.urls import include, path

from apps.ho_so import cong_khai as hs_cong_khai
from apps.khai_thac import cong_khai as kt_cong_khai
from apps.tai_khoan import views as tk_views

urlpatterns = [
    path("", tk_views.trang_chu, name="trang_chu"),
    path("huong-dan/", tk_views.huong_dan_du_lieu, name="huong_dan_du_lieu"),
    path("thuc-hanh/", include("apps.thuc_hanh.urls")),
    path("thuc-hanh/<slug:ma>/", tk_views.thuc_hanh, name="thuc_hanh"),
    path("tai-khoan/", include("apps.tai_khoan.urls")),
    path("don-vi/", include("apps.to_chuc.urls")),
    path("danh-muc/", include("apps.danh_muc.urls")),
    path("kho/", include("apps.kho.urls")),
    path("ho-so/", include("apps.ho_so.urls")),
    path("khai-thac/", include("apps.khai_thac.urls")),
    path("tra-cuu/", kt_cong_khai.tra_cuu, name="tra_cuu_cong_khai"),
    path("tra-cuu/lap-phieu/", kt_cong_khai.lap_phieu, name="lap_phieu_cong_khai"),
    path("mau-ho-so/", hs_cong_khai.mau_ho_so, name="mau_ho_so_cong_khai"),
    path("lap-ho-so/", hs_cong_khai.mo_cong_khai, name="mo_cong_khai"),
    path("lap-ho-so/<str:ma>/", hs_cong_khai.lap_cong_khai, name="lap_cong_khai"),
    path("lap-ho-so/<str:ma>/van-ban/<int:vb>/bo/", hs_cong_khai.bo_van_ban_cong_khai, name="bo_van_ban_cong_khai"),
    path("lap-ho-so/<str:ma>/ket-thuc/", hs_cong_khai.ket_thuc_cong_khai, name="ket_thuc_cong_khai"),
    path("lap-ho-so/<str:ma>/viec/<str:viec>/", hs_cong_khai.thao_tac_cong_khai, name="thao_tac_cong_khai"),
    path("lap-ho-so/<str:ma>/in/<str:mau>/", hs_cong_khai.in_cong_khai, name="in_cong_khai"),
    path("xet-huy/", include("apps.xet_huy.urls")),
    path("kiem-ke/", include("apps.kiem_ke.urls")),
    path("dieu-chuyen/", include("apps.dieu_chuyen.urls")),
    path("bao-cao/", include("apps.bao_cao.urls")),
    path("nhat-ky/", include("apps.nhat_ky.urls")),
    path("xoa/", include("apps.xoa_du_lieu.urls")),
    path("sao-luu/", include("apps.sao_luu.urls")),
    path("tro-ly/", include("apps.tro_ly.urls")),
]
# Không bật Django admin: mọi thao tác dữ liệu phải đi qua màn hình có kiểm tra quyền và ghi nhật ký.
