"""Điều chuyển hồ sơ lưu trữ (chi nhánh xác nhận 02/12/2026 cả ba trường hợp):
(a) chuyển hộp trong kho: chức năng Di chuyển hộp (apps.kho), không thuộc app này;
(b) chuyển hồ sơ sang đơn vị khác khi kết thúc hoạt động, tổ chức lại (QĐ 424 Đ35–37);
(c) chuyển hồ sơ sang hộp ở kho khác, hoặc ra khỏi chi nhánh (giao kho/chi nhánh khác quản lý).

QĐ 424 không có mẫu biên bản: in theo mẫu tự do.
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

    class Loai(models.TextChoices):
        DON_VI = "DON_VI", "Sang đơn vị khác (sáp nhập, chia tách)"
        HOP = "HOP", "Sang hộp ở kho khác (trong chi nhánh)"
        NGOAI = "NGOAI", "Ra kho, chi nhánh khác (giao nơi khác quản lý)"

    class TruongHop(models.TextChoices):
        KET_THUC = "KET_THUC", "Đơn vị kết thúc hoạt động (Đ36)"
        CHIA = "CHIA", "Chia đơn vị, chấm dứt đơn vị cũ (Đ37 k1)"
        TACH = "TACH", "Tách đơn vị (Đ37 k2)"
        SAP_NHAP = "SAP_NHAP", "Sáp nhập, hợp nhất, chuyển đổi, điều chỉnh chức năng (Đ37 k3)"
        KHAC = "KHAC", "Khác (sắp xếp kho, giao nơi khác quản lý…)"

    loai = models.CharField("Loại điều chuyển", max_length=10, choices=Loai.choices, default=Loai.DON_VI)
    truong_hop = models.CharField("Trường hợp", max_length=10, choices=TruongHop.choices)
    can_cu = models.CharField("Căn cứ (số, ngày quyết định, văn bản chỉ đạo)", max_length=500)
    tu_don_vi = models.ForeignKey("to_chuc.DonVi", verbose_name="Đơn vị có hồ sơ", on_delete=models.PROTECT,
                                  related_name="+", null=True, blank=True,
                                  help_text="Sang đơn vị khác, ra chi nhánh khác: chọn hồ sơ của đơn vị này.")
    den_don_vi = models.ForeignKey("to_chuc.DonVi", verbose_name="Đơn vị nhận", on_delete=models.PROTECT,
                                   related_name="+", null=True, blank=True)
    tu_hop = models.ForeignKey("kho.Hop", verbose_name="Từ hộp", on_delete=models.PROTECT, related_name="+",
                               null=True, blank=True)
    den_hop = models.ForeignKey("kho.Hop", verbose_name="Đến hộp", on_delete=models.PROTECT, related_name="+",
                                null=True, blank=True)
    noi_nhan = models.CharField("Nơi nhận (kho, chi nhánh khác)", max_length=255, blank=True)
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
        return f"Điều chuyển số {self.pk}: {self.tu} → {self.den}"

    @property
    def tu(self):
        return self.tu_hop if self.loai == self.Loai.HOP else self.tu_don_vi

    @property
    def den(self):
        if self.loai == self.Loai.HOP:
            return self.den_hop
        return self.noi_nhan if self.loai == self.Loai.NGOAI else self.den_don_vi

    def clean(self):
        super().clean()
        L = self.Loai
        if self.loai == L.DON_VI:
            if not self.tu_don_vi_id or not self.den_don_vi_id:
                raise ValidationError({"den_don_vi": "Chọn đơn vị có hồ sơ và đơn vị nhận."})
            if self.tu_don_vi_id == self.den_don_vi_id:
                raise ValidationError({"den_don_vi": "Đơn vị nhận phải khác đơn vị giao."})
        elif self.loai == L.HOP:
            if not self.tu_hop_id or not self.den_hop_id:
                raise ValidationError({"den_hop": "Chọn hộp nguồn và hộp đích."})
            if self.tu_hop_id == self.den_hop_id:
                raise ValidationError({"den_hop": "Hộp đích phải khác hộp nguồn."})
            if not self.den_hop.con_su_dung:
                raise ValidationError({"den_hop": "Hộp đích đã ngừng sử dụng."})
        elif self.loai == L.NGOAI:
            if not self.tu_don_vi_id:
                raise ValidationError({"tu_don_vi": "Chọn đơn vị có hồ sơ."})
            if not (self.noi_nhan or "").strip():
                raise ValidationError({"noi_nhan": "Ghi kho, chi nhánh nhận."})

    def delete(self, *args, **kwargs):
        raise ValidationError("Không xóa đợt điều chuyển.")


class DongDieuChuyen(models.Model):
    dot = models.ForeignKey(DotDieuChuyen, on_delete=models.PROTECT, related_name="dong")
    ho_so = models.ForeignKey("ho_so.HoSo", on_delete=models.PROTECT, related_name="dieu_chuyen")
    don_vi_cu = models.ForeignKey("to_chuc.DonVi", on_delete=models.PROTECT, related_name="+")
    hop_cu = models.ForeignKey("kho.Hop", on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    trang_thai_cu = models.CharField(max_length=20, blank=True)
    con_trong_dot = models.BooleanField(default=True, editable=False)

    class Meta:
        verbose_name = "Hồ sơ điều chuyển"
        verbose_name_plural = "Hồ sơ điều chuyển"
        ordering = ["dot", "id"]
        default_permissions = ()

    def delete(self, *args, **kwargs):
        raise ValidationError("Không xóa dòng điều chuyển; bỏ ra khi đang lập.")
