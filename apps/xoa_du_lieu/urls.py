from django.urls import path

from . import views as v

urlpatterns = [
    path("", v.quan_tri, name="xoa_quan_tri"),
    path("<slug:loai>/", v.xac_nhan, name="xoa_xac_nhan"),
]
