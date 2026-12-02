from django.apps import AppConfig


class NhatKyConfig(AppConfig):
    name = "apps.nhat_ky"
    verbose_name = "Nhật ký hệ thống"

    def ready(self):
        from . import theo_doi

        theo_doi.dang_ky_mac_dinh()
