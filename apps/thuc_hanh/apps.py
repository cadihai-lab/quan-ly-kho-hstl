from django.apps import AppConfig


class ThucHanhConfig(AppConfig):
    name = "apps.thuc_hanh"
    verbose_name = "Thực hành"

    def ready(self):
        from django.contrib.auth.signals import user_logged_out

        from . import kho_thu

        user_logged_out.connect(kho_thu.khi_dang_xuat, dispatch_uid="thuc_hanh_dang_xuat")
