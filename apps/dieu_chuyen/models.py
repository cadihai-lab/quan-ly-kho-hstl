"""Điều chuyển hồ sơ lưu trữ sang đơn vị khác khi kết thúc hoạt động, tổ chức lại (QĐ 424 Đ35–37).

Đề xuất 02/12/2026 (phương án b), chờ chi nhánh xác nhận. QĐ 424 không có mẫu biên bản: in theo mẫu tự do.
Hồ sơ giữ nguyên lịch sử: đơn vị cũ ghi trên từng dòng; mọi thay đổi ghi nhật ký.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class DotDieuChuyen(models.Model):
    class TrangThai(models.TextChoices):
        NHAP = "NHAP", "Đang lập"
        CHO_XAC_NHAN = "CHO_XAC_NHAN", "Chờ Lãnh đạo lưu trữ xác nhận"
        DA_DIEU_CHUYEN = "DA_DIEU_CHUYEN", "Đã điều chuyển"
        HUY = "HUY", "Đã hủy đợt"

    class TruongHop(models.TextChoices):
        KET_THUC = "KET_THUC", "Đơn vị kết thúc hoạt động (Đ36)"
        CHIA = "CHIA", "Chia đơn vị, chấm dứt đơn vị cũ (Đ37 k1)"
        TACH = "TACH", "Tách đơn vị (Đ37 k2)"
        SAP_NHAP = "SAP_NHAP", "Sáp nhập, hợp nhất, chuyển đổi, điều chỉnh chức năng (Đ37 k3)"

    truong_hop = models.CharField("Trường hợp", max_length=10, choices=TruongHop.choices)
    can_cu = models.CharField("Căn cứ (số, ngày quyết định)", max_length=500)
    tu_don_vi = models.ForeignKey("to_chuc.DonVi", verbose_name="Đơn vị giao", on_delete=models.PROTECT,
                                  related_name="+")
    den_don_vi = models.ForeignKey("to_chuc.DonVi", verbose_name="Đơn vị nhận", on_delete=models.PROTECT,
                                   related_name="+")
    ghi_chu = models.TextField("Ghi chú", blank=True)
    trang_thai = models.CharField(max_length=20, choices=TrangThai.choices, default=TrangThai.NHAP)
    nguoi_lap = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    ngay_tao = models.DateTimeField(auto_now_add=True)
    nguoi_xac_nhan = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+",
                                       null=True, blank=True)
    thoi_diem_xac_nhan = models.DateTimeField(null=True, blank=True)
    ly_do = models.TextField("Lý do trả lại / hủy", blank=True)
    ban_quet = models.FileField("Bản quét biên bản bàn giao đã ký (PDF)", upload_to="dieu_chuyen/", blank=True)

    class Meta:
        verbose_name = "Đợt điều chuyển hồ sơ"
        verbose_name_plural = "Đợt điều chuyển hồ sơ"
        ordering = ["-ngay_tao", "-id"]
        default_permissions = ()

    def __str__(self):
        return f"Điều chuyển số {self.pk}: {self.tu_don_vi} → {self.den_don_vi}"

    def clean(self):
        super().clean()
        if self.tu_don_vi_id and self.tu_don_vi_id == self.den_don_vi_id:
            raise ValidationError({"den_don_vi": "Đơn vị nhận phải khác đơn vị giao."})

    def delete(self, *args, **kwargs):
        raise ValidationError("Không xóa đợt điều chuyển.")


class DongDieuChuyen(models.Model):
    dot = models.ForeignKey(DotDieuChuyen, on_delete=models.PROTECT, related_name="dong")
    ho_so = models.ForeignKey("ho_so.HoSo", on_delete=models.PROTECT, related_name="dieu_chuyen")
    don_vi_cu = models.ForeignKey("to_chuc.DonVi", on_delete=models.PROTECT, related_name="+")
    con_trong_dot = models.BooleanField(default=True, editable=False)

    class Meta:
        verbose_name = "Hồ sơ điều chuyển"
        verbose_name_plural = "Hồ sơ điều chuyển"
        ordering = ["dot", "id"]
        default_permissions = ()

    def delete(self, *args, **kwargs):
        raise ValidationError("Không xóa dòng điều chuyển; bỏ ra khi đang lập.")
