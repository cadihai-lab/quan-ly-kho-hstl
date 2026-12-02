from django.urls import path

from . import views as v

urlpatterns = [path("", v.thong_ke, name="bao_cao_thong_ke")]
