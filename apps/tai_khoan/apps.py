from django.apps import AppConfig


class TaiKhoanConfig(AppConfig):
    name = "apps.tai_khoan"
    verbose_name = "Tài khoản và phân quyền"

    def ready(self):
        from . import tin_hieu  # noqa: F401
