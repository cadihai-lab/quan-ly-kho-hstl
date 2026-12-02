from django.urls import path

from . import views as v

urlpatterns = [
    path("", v.phieu_ds, name="phieu_ds"),
    path("them/", v.phieu_them, name="phieu_them"),
    path("so-m12/", v.so_m12, name="so_m12"),
    path("<int:pk>/", v.phieu_chi_tiet, name="phieu_chi_tiet"),
    path("<int:pk>/sua/", v.phieu_sua, name="phieu_sua"),
    path("<int:pk>/gui/", v.phieu_gui, name="phieu_gui"),
    path("<int:pk>/huy/", v.phieu_huy, name="phieu_huy"),
    path("<int:pk>/kiem-tra/", v.phieu_kiem_tra, name="phieu_kiem_tra"),
    path("<int:pk>/duyet/", v.phieu_duyet, name="phieu_duyet"),
    path("<int:pk>/giao/", v.phieu_giao, name="phieu_giao"),
    path("<int:pk>/nhan-lai/", v.phieu_nhan_lai, name="phieu_nhan_lai"),
    path("<int:pk>/bien-ban/", v.bien_ban_them, name="bien_ban_them"),
    path("<int:pk>/in/<str:mau>/", v.phieu_in, name="phieu_in"),
    path("<int:pk>/tep/<str:loai>.pdf", v.tep_xem, name="tep_xem"),
    path("<int:pk>/tep/<str:loai>/", v.tep_tai_len, name="tep_tai_len"),
    path("bien-ban/<int:pk>/in/", v.bien_ban_in, name="bien_ban_in"),
]
