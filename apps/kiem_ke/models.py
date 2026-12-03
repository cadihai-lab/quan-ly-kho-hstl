"""Kiểm kê kho lưu trữ: đối chiếu hồ sơ thực tế trong hộp với dữ liệu hệ thống.

Căn cứ: QĐ 424 Đ10 k1a, k1d, k2 (lập sổ quản lý; kiểm tra định kỳ, đột xuất kho và hồ sơ; nắm số lượng, chất
lượng, báo cáo đề xuất xử lý). QT 2719 và QĐ 424 không có mẫu biên bản kiểm kê: biên bản in theo mẫu tự do,
chờ chi nhánh cung cấp mẫu riêng nếu có.

Kiểm kê chỉ GHI NHẬN kết quả, không tự sửa trạng thái hay vị trí hồ sơ; chênh lệch được báo cáo để xử lý.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class DotKiemKe(models.Model):
    class TrangThai(models.TextChoices):
        DANG_KIEM = "DANG_KIEM", "Đang kiểm kê"
        HOAN_TAT = "HOAN_TAT", "Đã kết thúc"
        DUNG = "DUNG", "Dừng, không hoàn thành"

    class Loai(models.TextChoices):
        DINH_KY = "DINH_KY", "Định kỳ"
        DOT_XUAT = "DOT_XUAT", "Đột xuất"

    ten = models.CharField("Tên đợt", max_length=255)
    loai = models.CharField("Loại kiểm kê", max_length=10, choices=Loai.choices, default=Loai.DINH_KY)
    pham_vi = models.ForeignKey("kho.ViTri", verbose_name="Phạm vi (kho, phòng, giá…)", on_delete=models.PROTECT,
                                related_name="+", help_text="Kiểm kê mọi hộp nằm trong vị trí này và các vị trí con.")
    can_cu = models.CharField("Căn cứ", max_length=500, blank=True, help_text="Kế hoạch, văn bản chỉ đạo (nếu có).")
    thanh_phan = models.TextField("Thành phần tham gia (mỗi dòng: họ tên - chức vụ)", blank=True)
    ket_luan = models.TextField("Nhận xét, kiến nghị", blank=True)
    trang_thai = models.CharField(max_length=20, choices=TrangThai.choices, default=TrangThai.DANG_KIEM)
    ly_do_dung = models.TextField("Lý do dừng", blank=True)
    nguoi_lap = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    ngay_tao = models.DateTimeField(auto_now_add=True)
    ngay_ket_thuc = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Đợt kiểm kê"
        verbose_name_plural = "Đợt kiểm kê"
        ordering = ["-ngay_tao", "-id"]
        default_permissions = ()

    def __str__(self):
        return f"Đợt kiểm kê số {self.pk} - {self.ten}"

    def delete(self, *args, **kwargs):
        raise ValidationError("Không xóa đợt kiểm kê.")


class HopKiemKe(models.Model):
    """Đơn vị kiểm trong đợt, chụp lại lúc lập đợt: một hộp/cặp/bìa, hoặc nhóm hồ sơ để rời tại một tầng kệ
    (hop rỗng, vi_tri là tầng kệ đó)."""

    dot = models.ForeignKey(DotKiemKe, on_delete=models.PROTECT, related_name="hop")
    hop = models.ForeignKey("kho.Hop", on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    vi_tri = models.ForeignKey("kho.ViTri", on_delete=models.PROTECT, related_name="+",
                               help_text="Vị trí theo hệ thống lúc lập đợt.")
    da_kiem = models.BooleanField(default=False)
    khong_tim_thay = models.BooleanField("Không tìm thấy hộp", default=False)
    sai_vi_tri = models.CharField("Thực tế hộp nằm ở (nếu khác hệ thống)", max_length=255, blank=True)
    tinh_trang = models.CharField("Tình trạng hộp, nhãn", max_length=500, blank=True)
    nguoi_kiem = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True,
                                   blank=True)
    thoi_diem = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Hộp trong đợt kiểm kê"
        verbose_name_plural = "Hộp trong đợt kiểm kê"
        ordering = ["dot", "hop__ma", "vi_tri__ma"]
        default_permissions = ()
        constraints = [models.UniqueConstraint(fields=["dot", "hop"], name="mot_hop_mot_lan_moi_dot"),
                       models.UniqueConstraint(fields=["dot", "vi_tri"], condition=models.Q(hop__isnull=True),
                                               name="mot_tang_de_roi_mot_lan_moi_dot")]

    @property
    def de_roi(self):
        return self.hop_id is None

    @property
    def ma(self):
        return self.hop.ma if self.hop_id else self.vi_tri.ma

    def __str__(self):
        return str(self.hop) if self.hop_id else f"Hồ sơ để rời tại {self.vi_tri.ma}"

    def delete(self, *args, **kwargs):
        raise ValidationError("Không xóa kết quả kiểm kê.")


class DongKiemKe(models.Model):
    class KetQua(models.TextChoices):
        CHUA_KIEM = "CHUA_KIEM", "Chưa kiểm"
        CO = "CO", "Có, đúng"
        THIEU = "THIEU", "Thiếu"
        HU_HONG = "HU_HONG", "Có, hư hỏng"
        THUA = "THUA", "Thừa (hệ thống không ghi ở đây)"

    hop_kiem_ke = models.ForeignKey(HopKiemKe, on_delete=models.PROTECT, related_name="dong")
    ho_so = models.ForeignKey("ho_so.HoSo", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    mo_ta = models.CharField("Mô tả hồ sơ thừa không có trong hệ thống", max_length=500, blank=True)
    theo_he_thong = models.BooleanField(default=True, editable=False,
                                        help_text="True: hồ sơ hệ thống ghi nằm trong hộp lúc lập đợt.")
    dang_muon = models.BooleanField(default=False, editable=False,
                                    help_text="Lúc lập đợt hồ sơ đang cho mượn theo phiếu khai thác.")
    ket_qua = models.CharField(max_length=10, choices=KetQua.choices, default=KetQua.CHUA_KIEM)
    ghi_chu = models.CharField("Ghi chú", max_length=500, blank=True)

    class Meta:
        verbose_name = "Kết quả kiểm kê hồ sơ"
        verbose_name_plural = "Kết quả kiểm kê hồ sơ"
        ordering = ["hop_kiem_ke", "-theo_he_thong", "ho_so__ho_so_so", "id"]
        default_permissions = ()

    def delete(self, *args, **kwargs):
        raise ValidationError("Không xóa kết quả kiểm kê.")
