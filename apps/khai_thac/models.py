"""Sử dụng tài liệu lưu trữ theo QT 2719 Điều 12: phiếu yêu cầu (M13), giao nhận (M14), sổ theo dõi (M12),
biên bản hư hỏng/mất (M15).

Không xóa phiếu, giao nhận, biên bản: chỉ hủy (khi chưa duyệt) và ghi lý do.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class PhieuYeuCau(models.Model):
    class HinhThuc(models.TextChoices):
        TAI_CHO = "TAI_CHO", "Đọc tại chỗ (phòng đọc)"
        MANG_RA = "MANG_RA", "Mang ra khỏi phòng, kho lưu trữ"
        BAN_SAO = "BAN_SAO", "Cấp bản sao"
        BAN_SAO_XAC_THUC = "BAN_SAO_XAC_THUC", "Cấp bản sao có xác thực"

    class TrangThai(models.TextChoices):
        NHAP = "NHAP", "Đang lập"
        CHO_KIEM_TRA = "CHO_KIEM_TRA", "Chờ người quản lý kho kiểm tra"
        CHO_DUYET = "CHO_DUYET", "Chờ Lãnh đạo lưu trữ duyệt"
        DA_DUYET = "DA_DUYET", "Đã duyệt, chờ giao"
        DANG_SU_DUNG = "DANG_SU_DUNG", "Đang sử dụng"
        HOAN_TAT = "HOAN_TAT", "Hoàn tất"
        TRA_LAI = "TRA_LAI", "Trả lại để bổ sung"
        TU_CHOI = "TU_CHOI", "Không duyệt"
        DA_HUY = "DA_HUY", "Người lập đã hủy"

    # Người sử dụng tài liệu
    nguoi_lap = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True,
                                  blank=True, help_text="Trống khi phiếu lập không đăng nhập.")
    # Chi nhánh xác nhận 04/12/2026: người không có tài khoản được lập phiếu từ máy trong mạng nội bộ; tự khai danh tính,
    # người quản lý kho đối chiếu người thật khi giao (ký M14).
    khong_dang_nhap = models.BooleanField("Lập không đăng nhập", default=False, editable=False)
    so_dien_thoai = models.CharField("Số điện thoại liên hệ", max_length=30, blank=True)
    ip_lap = models.GenericIPAddressField("Địa chỉ máy lập phiếu", null=True, blank=True, editable=False)
    nguoi_su_dung = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Người sử dụng (có tài khoản)",
                                      on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    ho_ten = models.CharField("Họ và tên người sử dụng tài liệu", max_length=150)
    chuc_vu = models.CharField("Chức vụ", max_length=150, blank=True)
    don_vi = models.ForeignKey("to_chuc.DonVi", verbose_name="Đơn vị công tác (trong Agribank)",
                               on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    ben_ngoai = models.BooleanField("Người ngoài Agribank", default=False)
    co_quan = models.CharField("Cơ quan, đơn vị (ngoài Agribank)", max_length=255, blank=True)
    giay_gioi_thieu = models.CharField("Số giấy giới thiệu / công văn đề nghị", max_length=150, blank=True)
    giay_to_tuy_than = models.CharField("Loại, số giấy tờ tùy thân", max_length=150, blank=True,
                                        help_text="Ví dụ: CCCD số … Không tải ảnh giấy tờ tùy thân.")
    # Nội dung yêu cầu (M13, M12)
    hinh_thuc = models.CharField("Hình thức sử dụng", max_length=20, choices=HinhThuc.choices)
    muc_dich = models.TextField("Mục đích sử dụng")
    noi_dung = models.TextField("Hồ sơ, tài liệu yêu cầu", help_text="Số, ký hiệu, ngày tháng, trích yếu văn bản…")
    so_luong = models.PositiveIntegerField("Số lượng đọc / bản sao / hồ sơ mang ra")
    han_tra = models.DateField("Thời gian sử dụng đến ngày", null=True, blank=True,
                               help_text="Bắt buộc khi đọc tại chỗ hoặc mang ra khỏi phòng, kho (QT 2719 Đ12 B1).")
    ghi_chu = models.TextField("Ghi chú", blank=True)
    da_duyet_van_ban = models.BooleanField(
        "Văn bản/Tờ trình đề nghị đã được lãnh đạo duyệt", default=False,
        help_text="Người lập xác nhận trước khi gửi (QT 2719 Đ12 B1). Không bắt buộc tải bản quét.")
    van_ban_de_nghi = models.FileField("Bản quét Văn bản/Tờ trình (PDF, không bắt buộc)",
                                       upload_to="khai_thac/de_nghi/", blank=True)
    so_van_ban = models.CharField("Số, ngày Văn bản/Tờ trình", max_length=150, blank=True)
    ho_so = models.ManyToManyField("ho_so.HoSo", verbose_name="Hồ sơ giao", blank=True, related_name="phieu_khai_thac")
    # Xử lý
    trang_thai = models.CharField(max_length=20, choices=TrangThai.choices, default=TrangThai.NHAP)
    ngay_tao = models.DateTimeField(auto_now_add=True)
    thoi_diem_gui = models.DateTimeField(null=True, blank=True)
    nguoi_kiem_tra = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+",
                                       null=True, blank=True)
    thoi_diem_kiem_tra = models.DateTimeField(null=True, blank=True)
    nguoi_duyet = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+",
                                    null=True, blank=True)
    thoi_diem_duyet = models.DateTimeField(null=True, blank=True)
    y_kien = models.TextField("Ý kiến / lý do gần nhất", blank=True)
    ban_quet = models.FileField("Bản quét M13 đã ký (PDF)", upload_to="khai_thac/m13/", blank=True)

    class Meta:
        verbose_name = "Phiếu yêu cầu sử dụng tài liệu"
        verbose_name_plural = "Phiếu yêu cầu sử dụng tài liệu"
        ordering = ["-ngay_tao", "-id"]
        default_permissions = ()
        constraints = [models.CheckConstraint(name="phieu_co_nguoi_lap_hoac_khong_dang_nhap",
                                              condition=models.Q(nguoi_lap__isnull=False)
                                              | models.Q(khong_dang_nhap=True))]

    def __str__(self):
        return f"Phiếu yêu cầu số {self.pk}"

    @property
    def can_hoan_tra(self):
        return self.hinh_thuc in (self.HinhThuc.TAI_CHO, self.HinhThuc.MANG_RA)

    @property
    def ten_don_vi(self):
        return self.co_quan if self.ben_ngoai else (self.don_vi.ten if self.don_vi_id else "")

    @property
    def sua_duoc(self):
        return self.trang_thai in (self.TrangThai.NHAP, self.TrangThai.TRA_LAI)

    def clean(self):
        super().clean()
        if self.ben_ngoai:
            if not self.co_quan:
                raise ValidationError({"co_quan": "Ghi cơ quan, đơn vị của người ngoài Agribank."})
            if not self.giay_gioi_thieu:
                raise ValidationError({"giay_gioi_thieu": "Người ngoài Agribank phải có giấy giới thiệu hoặc công văn "
                                                          "đề nghị (QĐ 424 Đ14)."})
            if not self.giay_to_tuy_than:
                raise ValidationError({"giay_to_tuy_than": "Ghi loại, số giấy tờ tùy thân (QĐ 424 Đ14)."})
        elif not self.don_vi_id:
            raise ValidationError({"don_vi": "Chọn đơn vị công tác."})
        if self.khong_dang_nhap:
            if self.ben_ngoai:
                raise ValidationError("Người ngoài Agribank liên hệ cán bộ lưu trữ để lập phiếu.")
            if not (self.so_dien_thoai or "").strip():
                raise ValidationError({"so_dien_thoai": "Ghi số điện thoại để cán bộ lưu trữ liên hệ."})
        if self.can_hoan_tra and not self.han_tra:
            raise ValidationError({"han_tra": "Ghi thời gian sử dụng đến ngày nào."})

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa phiếu yêu cầu.")


class GiaoNhan(models.Model):
    """Một lần giao tài liệu theo phiếu: dòng của sổ M12 và nội dung biên bản M14 (kể cả phần hoàn trả)."""

    phieu = models.OneToOneField(PhieuYeuCau, on_delete=models.PROTECT, related_name="giao_nhan")
    nguoi_giao = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Người quản lý kho giao",
                                   on_delete=models.PROTECT, related_name="+")
    thoi_gian_giao = models.DateTimeField("Thời gian giao")
    so_luong = models.PositiveIntegerField("Số lượng giao")
    nguoi_ky_ban_sao = models.CharField("Họ tên, chức vụ người ký bản sao có xác thực", max_length=200, blank=True)
    ghi_chu = models.TextField("Ghi chú", blank=True)
    # Hoàn trả (M14 phần dưới)
    nguoi_tra = models.CharField("Họ và tên người trả", max_length=150, blank=True)
    chuc_vu_tra = models.CharField("Chức vụ người trả", max_length=150, blank=True)
    thoi_gian_tra = models.DateTimeField("Thời gian trả", null=True, blank=True)
    tinh_trang_tra = models.TextField("Tình trạng tài liệu khi nhận lại", blank=True)
    nguoi_nhan_lai = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Người quản lý kho nhận lại",
                                       on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    ban_quet = models.FileField("Bản quét M14 đã ký (PDF)", upload_to="khai_thac/m14/", blank=True)

    class Meta:
        verbose_name = "Giao nhận tài liệu"
        verbose_name_plural = "Sổ theo dõi sử dụng tài liệu"
        ordering = ["thoi_gian_giao", "id"]
        default_permissions = ()

    def __str__(self):
        return f"Giao nhận theo phiếu số {self.phieu_id}"

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa sổ theo dõi sử dụng tài liệu.")


class BienBanHuHong(models.Model):
    """M15: biên bản về việc làm hư hỏng/mất tài liệu lưu trữ."""

    class Loai(models.TextChoices):
        HU_HONG = "HU_HONG", "Hư hỏng"
        MAT = "MAT", "Mất"

    giao_nhan = models.ForeignKey(GiaoNhan, on_delete=models.PROTECT, related_name="bien_ban")
    loai = models.CharField("Đã làm", max_length=10, choices=Loai.choices)
    ho_ten = models.CharField("Họ và tên", max_length=150)
    chuc_vu = models.CharField("Chức vụ", max_length=150, blank=True)
    dia_chi = models.CharField("Địa chỉ", max_length=255, blank=True)
    don_vi_cong_tac = models.CharField("Đơn vị công tác", max_length=255, blank=True)
    ngay = models.DateField("Ngày lập")
    nguoi_lap = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    ngay_tao = models.DateTimeField(auto_now_add=True)
    ban_quet = models.FileField("Bản quét M15 đã ký (PDF)", upload_to="khai_thac/m15/", blank=True)

    class Meta:
        verbose_name = "Biên bản hư hỏng/mất tài liệu"
        verbose_name_plural = "Biên bản hư hỏng/mất tài liệu"
        ordering = ["-ngay", "-id"]
        default_permissions = ()

    def __str__(self):
        return f"Biên bản {self.get_loai_display().lower()} số {self.pk}"

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa biên bản.")


class DongBienBan(models.Model):
    bien_ban = models.ForeignKey(BienBanHuHong, on_delete=models.PROTECT, related_name="dong")
    so_ky_hieu = models.CharField("Số ký hiệu văn bản", max_length=150, blank=True)
    trich_yeu = models.TextField("Trích yếu văn bản")
    so_trang = models.PositiveIntegerField("Số trang", null=True, blank=True)
    ghi_chu = models.CharField("Ghi chú", max_length=255, blank=True)

    class Meta:
        ordering = ["id"]
        default_permissions = ()

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa dòng biên bản.")
