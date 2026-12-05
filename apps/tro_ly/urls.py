from django.urls import path

from . import views as v

urlpatterns = [path("hoi/", v.hoi, name="tro_ly_hoi"), path("nghe/", v.nghe, name="tro_ly_nghe"),
               path("xep/", v.xep, name="tro_ly_xep")]
