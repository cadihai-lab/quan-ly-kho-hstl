from django.core.management.base import BaseCommand

from apps.thuc_hanh import kho_thu


class Command(BaseCommand):
    help = "Xóa kho thử của chế độ Thực hành quá 12 giờ không dùng và kho mồ côi."

    def handle(self, *args, **options):
        self.stdout.write(f"Đã xóa {kho_thu.don_het_han()} kho thử.")
