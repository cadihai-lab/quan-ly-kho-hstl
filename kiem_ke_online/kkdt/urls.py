from django.urls import path

from . import views_may as m
from . import views_quan_ly as q

urlpatterns = [
    path("", m.trang),
    path("sw.js", m.sw),
    path("khoe/", m.khoe),
    path("api/vao/", m.vao),
    path("api/goi/", m.tai_goi),
    path("api/dong-bo/", m.dong_bo),
    path("quan-ly/", q.ds_dot, name="ds_dot"),
    path("quan-ly/dang-nhap/", q.dang_nhap, name="dang_nhap"),
    path("quan-ly/dang-xuat/", q.dang_xuat, name="dang_xuat"),
    path("quan-ly/<int:pk>/", q.dot, name="dot"),
    path("quan-ly/<int:pk>/ket-qua/", q.tai_ket_qua, name="tai_ket_qua"),
    path("quan-ly/<int:pk>/dong/", q.dong, name="dong"),
    path("quan-ly/<int:pk>/mo/", q.mo, name="mo"),
    path("quan-ly/<int:pk>/xoa/", q.xoa, name="xoa"),
]
