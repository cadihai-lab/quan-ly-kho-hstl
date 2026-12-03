"""Nạp sơ đồ mặt bằng cho một kho từ tệp JSON (xem cấu trúc ở apps/kho/dich_vu.py)."""
import json

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.kho import dich_vu
from apps.kho.models import ViTri
from apps.tai_khoan.models import NguoiDung


class Command(BaseCommand):
    help = "Nạp sơ đồ mặt bằng kho: manage.py nap_so_do <mã kho> <tệp.json> --nguoi <tên đăng nhập>"

    def add_arguments(self, parser):
        parser.add_argument("ma_kho")
        parser.add_argument("tep")
        parser.add_argument("--nguoi", required=True, help="Tên đăng nhập người nạp (ghi nhật ký).")
        parser.add_argument("--kiem-tra", action="store_true", help="Chỉ kiểm tra, không lưu.")

    def handle(self, ma_kho, tep, nguoi, kiem_tra, **o):
        kho = ViTri.objects.filter(ma__iexact=ma_kho, loai=ViTri.Loai.KHO).first()
        if kho is None:
            raise CommandError(f"Không có kho mã {ma_kho}.")
        u = NguoiDung.objects.filter(username=nguoi, is_active=True).first()
        if u is None:
            raise CommandError(f"Không có người dùng {nguoi}.")
        try:
            with open(tep, encoding="utf-8") as f:
                du_lieu = json.load(f)
        except (OSError, ValueError) as e:
            raise CommandError(f"Không đọc được tệp: {e}") from e
        if kiem_tra:
            loi = dich_vu.kiem_tra_so_do(kho, du_lieu)
            if loi:
                raise CommandError("\n".join(loi))
            self.stdout.write(self.style.SUCCESS(f"Sơ đồ hợp lệ: {len(du_lieu.get('o', []))} ô kệ."))
            return
        try:
            dich_vu.luu_so_do(kho, du_lieu, u)
        except ValidationError as e:
            raise CommandError("\n".join(e.messages)) from e
        self.stdout.write(self.style.SUCCESS(f"Đã nạp sơ đồ kho {kho.ma}: {len(du_lieu.get('o', []))} ô kệ."))
