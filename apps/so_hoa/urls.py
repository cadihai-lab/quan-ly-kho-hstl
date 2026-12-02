from django.urls import path

from . import views as v

urlpatterns = [
    path("", v.tien_do, name="so_hoa_tien_do"),
    path("ho-so/<int:pk>/", v.ho_so_so_hoa, name="ho_so_so_hoa"),
    path("tep/<int:pk>.pdf", v.tep_xem, name="so_hoa_tep"),
]
