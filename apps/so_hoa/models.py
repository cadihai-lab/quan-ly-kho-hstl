"""Bản số hóa tài liệu lưu trữ giấy (QĐ 424 Đ22, 23; QT 2719 Đ14 k6).

Chi nhánh chưa có chữ ký số, nên bản số hóa ở đây CHỈ dùng để tra cứu, không thay thế bản gốc (QĐ 424 Đ22 k1c).
Không xóa bản ghi; tải lại thì bản cũ chuyển "đã thay thế".
"""
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


def _ten_an_toan(chu):
    return re.sub(r"[^0-9A-Za-z._-]+", "-", chu or "").strip("-.") or "ho-so"


def duong_dan_tep(tep_so_hoa, _ten_goc):
    hs = tep_so_hoa.ho_so
    # Tên tệp theo QĐ 424 Đ23 k1d: mã hồ sơ và số thứ tự, cách nhau bởi dấu chấm. Thêm id để không trùng.
    return f"so_hoa/{hs.don_vi_id}/{hs.pk}/{tep_so_hoa.ten_tep}"


class TepSoHoa(models.Model):
    class MauSac(models.TextChoices):
        MAU = "MAU", "Ảnh màu"
        XAM = "XAM", "Đen trắng / thang xám"

    ho_so = models.ForeignKey("ho_so.HoSo", on_delete=models.PROTECT, related_name="tep_so_hoa")
    stt = models.PositiveIntegerField("Số thứ tự tài liệu trong hồ sơ")
    ten_tep = models.CharField("Tên tệp", max_length=255, editable=False)
    tep = models.FileField(upload_to=duong_dan_tep, max_length=500)
    trich_yeu = models.CharField("Tài liệu (số, ký hiệu, trích yếu)", max_length=500, blank=True,
                                 help_text="Để trống nếu số hóa cả hồ sơ thành một tệp.")
    so_trang = models.PositiveIntegerField("Số trang", null=True, blank=True)
    do_phan_giai = models.PositiveIntegerField("Độ phân giải khi quét (dpi)", null=True, blank=True,
                                               help_text="QĐ 424 Đ23: tối thiểu 200 dpi; bản đồ, bản vẽ 300 dpi.")
    mau_sac = models.CharField("Màu sắc", max_length=5, choices=MauSac.choices, default=MauSac.MAU)
    sha256 = models.CharField(max_length=64, editable=False)
    kich_thuoc = models.PositiveBigIntegerField("Dung lượng (byte)", editable=False)
    ghi_chu = models.CharField("Ghi chú", max_length=500, blank=True)
    con_hieu_luc = models.BooleanField(default=True, editable=False)
    thay_the_boi = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, editable=False,
                                     related_name="+")
    nguoi_tai = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    thoi_diem = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Bản số hóa"
        verbose_name_plural = "Bản số hóa"
        ordering = ["ho_so", "stt", "-thoi_diem"]
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(fields=["ho_so", "stt"], condition=models.Q(con_hieu_luc=True),
                                    name="mot_ban_hieu_luc_moi_stt"),
        ]

    def __str__(self):
        return self.ten_tep

    def dat_ten(self):
        ma = self.ho_so.ma or (f"HS{self.ho_so.ho_so_so}" if self.ho_so.ho_so_so else f"ID{self.ho_so_id}")
        self.ten_tep = f"{_ten_an_toan(ma)}.{self.stt}.pdf"

    def delete(self, *args, **kwargs):
        raise ValidationError("Không xóa bản số hóa; tải bản mới để thay thế.")
