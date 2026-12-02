from django.core.management.base import BaseCommand, CommandError

from apps.nhat_ky import dich_vu


class Command(BaseCommand):
    help = "Kiểm tra chuỗi băm của nhật ký hệ thống (chạy định kỳ và sau mỗi lần phục hồi)."

    def handle(self, *args, **options):
        hop_le, so_dong, loi = dich_vu.kiem_tra_chuoi()
        for dong in loi:
            self.stderr.write(dong)
        if not hop_le:
            raise CommandError(f"Nhật ký KHÔNG toàn vẹn: {so_dong} dòng, {len(loi)} lỗi.")
        self.stdout.write(self.style.SUCCESS(f"Nhật ký toàn vẹn: {so_dong} dòng."))
