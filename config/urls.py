from django.urls import include, path

from apps.tai_khoan import views as tk_views

urlpatterns = [
    path("", tk_views.trang_chu, name="trang_chu"),
    path("tai-khoan/", include("apps.tai_khoan.urls")),
    path("don-vi/", include("apps.to_chuc.urls")),
    path("danh-muc/", include("apps.danh_muc.urls")),
    path("kho/", include("apps.kho.urls")),
    path("ho-so/", include("apps.ho_so.urls")),
    path("khai-thac/", include("apps.khai_thac.urls")),
    path("xet-huy/", include("apps.xet_huy.urls")),
    path("kiem-ke/", include("apps.kiem_ke.urls")),
    path("dieu-chuyen/", include("apps.dieu_chuyen.urls")),
    path("bao-cao/", include("apps.bao_cao.urls")),
    path("nhat-ky/", include("apps.nhat_ky.urls")),
]
# Không bật Django admin: mọi thao tác dữ liệu phải đi qua màn hình có kiểm tra quyền và ghi nhật ký.
