from django.urls import path

from . import views as v

urlpatterns = [
    path("", v.dot_ds, name="dieu_chuyen_ds"),
    path("them/", v.dot_them, name="dieu_chuyen_them"),
    path("<int:pk>/", v.dot_chi_tiet, name="dieu_chuyen_chi_tiet"),
    path("<int:pk>/bo-ra/<int:dong_id>/", v.dong_bo_ra, name="dieu_chuyen_bo_ra"),
    path("<int:pk>/gui/", v.dot_gui, name="dieu_chuyen_gui"),
    path("<int:pk>/xac-nhan/", v.dot_xac_nhan, name="dieu_chuyen_xac_nhan"),
    path("<int:pk>/huy/", v.dot_huy, name="dieu_chuyen_huy"),
    path("<int:pk>/tep/", v.tep_tai_len, name="dieu_chuyen_tep"),
    path("<int:pk>/tep.pdf", v.tep_xem, name="dieu_chuyen_tep_xem"),
    path("<int:pk>/bien-ban/", v.bien_ban, name="dieu_chuyen_bien_ban"),
]
