from django.urls import path

from . import views as v

urlpatterns = [path("hoi/", v.hoi, name="tro_ly_hoi")]
