"""Danh mục hồ sơ, tài liệu lưu trữ kèm thời hạn bảo quản.

Hệ thống không tự đặt thời hạn. Nội dung lấy từ quyết định ban hành danh mục của
Giám đốc chi nhánh (ví dụ QĐ 1876/QĐ-NHNo.KH-TH). Mỗi quyết định là một phiên bản:
- NHÁP: được nhập, sửa để đối chiếu với bản giấy.
- ĐANG HIỆU LỰC: đã ghi nhận ban hành, khóa không sửa được.
- HẾT HIỆU LỰC: bị phiên bản sau thay thế; hồ sơ đã gắn vẫn giữ thời hạn cũ.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class BangDanhMuc(models.Model):
    class TrangThai(models.TextChoices):
        NHAP = "NHAP", "Nháp"
        HIEU_LUC = "HIEU_LUC", "Đang hiệu lực"
        HET_HIEU_LUC = "HET_HIEU_LUC", "Hết hiệu lực"

    so_quyet_dinh = models.CharField("Số quyết định", max_length=100, unique=True,
                                     help_text="Ghi đúng như trên văn bản, ví dụ 1876/QĐ-NHNo.KH-TH.")
    ngay_quyet_dinh = models.DateField("Ngày quyết định")
    nguoi_ky = models.CharField("Người ký", max_length=150, help_text="Họ tên, chức vụ người ký quyết định.")
    hieu_luc_tu = models.DateField("Hiệu lực từ ngày")
    trich_yeu = models.CharField("Trích yếu", max_length=500, blank=True)
    thay_the = models.ForeignKey("self", verbose_name="Thay thế danh mục", null=True, blank=True,
                                 on_delete=models.PROTECT, related_name="bi_thay_the_boi")
    tep_quyet_dinh = models.FileField("Bản quét quyết định (PDF)", upload_to="danh_muc/", blank=True)
    nguoi_nhap_cuoi = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+",
                                        null=True, blank=True, help_text="Người nhập hoặc sửa nội dung lần cuối.")
    nguoi_da_sua = models.JSONField(default=list, editable=False)  # id mọi người đã nhập, sửa: không ai được tự ghi nhận
    trang_thai = models.CharField(max_length=20, choices=TrangThai.choices, default=TrangThai.NHAP)
    nguoi_tao = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+",
                                  null=True, blank=True)
    ngay_tao = models.DateTimeField(auto_now_add=True)
    nguoi_ghi_nhan = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+",
                                       null=True, blank=True)
    thoi_diem_ghi_nhan = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Danh mục hồ sơ (phiên bản)"
        verbose_name_plural = "Danh mục hồ sơ"
        ordering = ["-hieu_luc_tu", "-id"]
        default_permissions = ()

    def __str__(self):
        return f"Danh mục theo QĐ {self.so_quyet_dinh}"

    @property
    def sua_duoc(self):
        return self.trang_thai == self.TrangThai.NHAP

    def save(self, *args, **kwargs):
        if self.pk:
            cu = BangDanhMuc.objects.filter(pk=self.pk).values("trang_thai").first()
            if cu and cu["trang_thai"] != self.TrangThai.NHAP:
                raise ValidationError("Danh mục đã ban hành, không sửa được. Hãy lập bản sửa đổi, bổ sung.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa danh mục.")


class NhomHoSo(models.Model):
    bang = models.ForeignKey(BangDanhMuc, on_delete=models.PROTECT, related_name="nhom")
    ten = models.CharField("Tên nhóm", max_length=300)
    thu_tu = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Nhóm hồ sơ"
        verbose_name_plural = "Nhóm hồ sơ"
        ordering = ["bang", "thu_tu"]
        default_permissions = ()
        constraints = [models.UniqueConstraint(fields=["bang", "ten"], name="nhom_duy_nhat_trong_bang")]

    def __str__(self):
        return self.ten


class LoaiHoSo(models.Model):
    """Một dòng của danh mục: số và ký hiệu hồ sơ, tên loại, thời hạn bảo quản."""

    class LoaiThoiHan(models.TextChoices):
        VINH_VIEN = "VINH_VIEN", "Vĩnh viễn"
        SO_NAM = "SO_NAM", "Số năm"
        KHAC = "KHAC", "Khác (ghi theo văn bản)"

    bang = models.ForeignKey(BangDanhMuc, on_delete=models.PROTECT, related_name="loai_ho_so")
    nhom = models.ForeignKey(NhomHoSo, on_delete=models.PROTECT, related_name="loai_ho_so")
    stt = models.PositiveIntegerField("STT")
    ma = models.CharField("Số và ký hiệu hồ sơ", max_length=30)
    ten = models.TextField("Tên loại hồ sơ, tài liệu")
    loai_thoi_han = models.CharField("Loại thời hạn", max_length=20, choices=LoaiThoiHan.choices)
    so_nam = models.PositiveSmallIntegerField("Số năm", null=True, blank=True)
    thoi_han_nguyen_van = models.CharField("Thời hạn ghi trong văn bản", max_length=300,
                                           help_text="Chép nguyên văn cột Thời hạn bảo quản.")
    ghi_chu = models.CharField("Ghi chú", max_length=500, blank=True)

    class Meta:
        verbose_name = "Loại hồ sơ"
        verbose_name_plural = "Loại hồ sơ"
        ordering = ["bang", "stt"]
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(fields=["bang", "ma"], name="ma_loai_ho_so_duy_nhat_trong_bang"),
            models.UniqueConstraint(fields=["bang", "stt"], name="stt_duy_nhat_trong_bang"),
            models.CheckConstraint(
                name="so_nam_khop_loai_thoi_han",
                condition=(models.Q(loai_thoi_han="SO_NAM", so_nam__isnull=False)
                           | (~models.Q(loai_thoi_han="SO_NAM") & models.Q(so_nam__isnull=True))),
            ),
        ]

    def __str__(self):
        return f"{self.ma} - {self.ten[:80]}"

    @property
    def thoi_han_hien_thi(self):
        if self.loai_thoi_han == self.LoaiThoiHan.VINH_VIEN:
            return "Vĩnh viễn"
        if self.loai_thoi_han == self.LoaiThoiHan.SO_NAM:
            return f"{self.so_nam} năm"
        return self.thoi_han_nguyen_van

    def clean(self):
        super().clean()
        if self.loai_thoi_han == self.LoaiThoiHan.SO_NAM:
            lo, hi = settings.THOI_HAN_NAM_TOI_THIEU, settings.THOI_HAN_NAM_TOI_DA
            if self.so_nam is None or not (lo <= self.so_nam <= hi):
                raise ValidationError({"so_nam": f"Thời hạn có thời hạn phải từ {lo} đến {hi} năm (QĐ 424 Điều 9)."})
        elif self.so_nam is not None:
            raise ValidationError({"so_nam": "Chỉ ghi số năm khi loại thời hạn là Số năm."})
        if self.nhom_id and self.bang_id and self.nhom.bang_id != self.bang_id:
            raise ValidationError({"nhom": "Nhóm không thuộc danh mục này."})

    def save(self, *args, **kwargs):
        if self.bang_id and not BangDanhMuc.objects.filter(pk=self.bang_id, trang_thai=BangDanhMuc.TrangThai.NHAP).exists():
            raise ValidationError("Danh mục đã ban hành, không sửa được dòng nào.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Bỏ dòng của bản nháp bằng nút Bỏ trên trang danh mục (có ghi nhật ký).")
