import getpass
import os

from django.contrib.auth import password_validation
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.tai_khoan.models import NguoiDung, PhanCong, VaiTro
from apps.to_chuc.models import DonVi


class Command(BaseCommand):
    help = "Tạo tài khoản quản trị hệ thống đầu tiên (chỉ dùng khi cài đặt)."

    def add_arguments(self, parser):
        parser.add_argument("--ten-dang-nhap", required=True)
        parser.add_argument("--ho-ten", required=True)
        parser.add_argument("--ma-don-vi", required=True, help="Mã đơn vị gốc, ví dụ mã chi nhánh")
        parser.add_argument("--ten-don-vi", help="Tên đơn vị gốc nếu cần tạo mới")

    @transaction.atomic
    def handle(self, *args, **o):
        if NguoiDung.objects.filter(username__iexact=o["ten_dang_nhap"]).exists():
            raise CommandError("Tên đăng nhập đã tồn tại.")
        don_vi = DonVi.objects.filter(ma=o["ma_don_vi"].upper()).first()
        if don_vi is None:
            if not o.get("ten_don_vi"):
                raise CommandError("Chưa có đơn vị này; thêm --ten-don-vi để tạo.")
            don_vi = DonVi(ma=o["ma_don_vi"].upper(), ten=o["ten_don_vi"], loai=DonVi.Loai.CHI_NHANH)
            don_vi.save()
        # Bộ cài tự động (CAI_DAT.ps1) đưa mật khẩu tạm qua biến môi trường: người quản trị phải đổi ở lần đăng nhập đầu.
        mk = os.environ.get("KHO_HSTL_MAT_KHAU_QUAN_TRI", "")
        mat_khau_tam = bool(mk)
        if not mk:
            mk = getpass.getpass("Mật khẩu: ")
            if mk != getpass.getpass("Nhập lại: "):
                raise CommandError("Hai lần nhập không khớp.")
        user = NguoiDung(username=o["ten_dang_nhap"].lower(), ho_ten=o["ho_ten"], don_vi=don_vi)
        password_validation.validate_password(mk, user)
        user.set_password(mk)
        user.bat_buoc_doi_mat_khau = mat_khau_tam
        user.save()
        PhanCong.objects.create(nguoi_dung=user, vai_tro=VaiTro.objects.get(ma="QUAN_TRI_HE_THONG"),
                                van_ban_phan_cong="Khởi tạo hệ thống")
        self.stdout.write(self.style.SUCCESS(f"Đã tạo quản trị {user.username}."))
