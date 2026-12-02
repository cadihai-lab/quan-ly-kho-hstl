"""Sinh dữ liệu GIẢ để thử nghiệm. Không chứa thông tin khách hàng hay cán bộ thật."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.tai_khoan.models import NguoiDung, PhanCong, VaiTro
from apps.to_chuc.models import DonVi

MAT_KHAU_THU = "ThuNghiem@2026"


class Command(BaseCommand):
    help = "Tạo đơn vị và tài khoản giả để thử (chỉ chạy khi DJANGO_DEBUG=1)."

    @transaction.atomic
    def handle(self, *args, **o):
        if not settings.DEBUG:
            raise CommandError("Chỉ chạy được ở môi trường thử nghiệm (DJANGO_DEBUG=1).")
        goc, _ = DonVi.objects.get_or_create(ma="CN-THU", defaults={"ten": "Chi nhánh thử nghiệm", "loai": "CHI_NHANH"})
        don_vi = {}
        for ma, ten, loai in [("P-HC", "Phòng Hành chính (giả)", "PHONG"), ("P-KT", "Phòng Kế toán (giả)", "PHONG"),
                              ("PGD-A", "Phòng giao dịch A (giả)", "PGD")]:
            don_vi[ma], _ = DonVi.objects.get_or_create(ma=ma, defaults={"ten": ten, "loai": loai, "don_vi_cha": goc})
        mau = [
            ("quantri", "Quản trị Thử", "P-HC", "QUAN_TRI_HE_THONG", None),
            ("luutru", "Lưu trữ Thử", "P-HC", "CAN_BO_LUU_TRU", None),
            ("kiemsoat", "Kiểm soát Thử", "P-HC", "KIEM_TRA_KIEM_SOAT", None),
            ("ketoan", "Kế toán Thử", "P-KT", "CAN_BO_LAP_HO_SO", "P-KT"),
        ]
        for ten_dn, ho_ten, ma_dv, ma_vt, pham_vi in mau:
            if NguoiDung.objects.filter(username=ten_dn).exists():
                continue
            u = NguoiDung(username=ten_dn, ho_ten=ho_ten, don_vi=don_vi[ma_dv], bat_buoc_doi_mat_khau=False)
            u.set_password(MAT_KHAU_THU)
            u.save()
            PhanCong.objects.create(nguoi_dung=u, vai_tro=VaiTro.objects.get(ma=ma_vt),
                                    don_vi_pham_vi=don_vi[pham_vi] if pham_vi else None)
        self.stdout.write(self.style.SUCCESS(f"Đã tạo dữ liệu thử. Mật khẩu chung: {MAT_KHAU_THU}"))
