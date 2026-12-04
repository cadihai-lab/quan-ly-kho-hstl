"""Hồ sơ (đơn vị bảo quản), đợt nộp lưu (M04, M05) và đợt nhập kho (M06, M07, sổ M10) theo QT 2719.

Không xóa hồ sơ: dòng nháp nhập nhầm được đánh dấu "Đã hủy nháp", vẫn giữ lại.
"""
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

MAU_THOI_GIAN = re.compile(r"^(?:(\d{1,2})/)?(?:(\d{1,2})/)?(\d{4})$")


def nam_cua(thoi_gian):
    """'15/03/2024', '03/2024' hoặc '2024' -> 2024. Sai định dạng -> None."""
    m = MAU_THOI_GIAN.match((thoi_gian or "").strip())
    return int(m.group(3)) if m else None


def kiem_tra_thoi_gian(gia_tri):
    m = MAU_THOI_GIAN.match((gia_tri or "").strip())
    if not m:
        raise ValidationError("Ghi theo dạng ngày/tháng/năm, tháng/năm hoặc năm (ví dụ 15/03/2024, 03/2024, 2024).")
    a, b, nam = m.groups()
    if b is not None:  # ngày/tháng/năm
        ngay, thang = int(a), int(b)
        import datetime

        try:
            datetime.date(int(nam), thang, ngay)
        except ValueError as e:
            raise ValidationError("Ngày không hợp lệ.") from e
    elif a is not None and not 1 <= int(a) <= 12:
        raise ValidationError("Tháng không hợp lệ.")


class Phong(models.Model):
    """Phông lưu trữ. Hồ sơ số và số quản lý đánh liên tục trong mỗi phông."""

    so = models.CharField("Phông số", max_length=30, unique=True)
    ten = models.CharField("Tên phông", max_length=255)
    con_su_dung = models.BooleanField("Đang sử dụng", default=True)

    class Meta:
        verbose_name = "Phông lưu trữ"
        verbose_name_plural = "Phông lưu trữ"
        ordering = ["so"]
        default_permissions = ()

    def __str__(self):
        return f"Phông {self.so} - {self.ten}"

    def so_tiep_theo(self, truong):
        lon_nhat = self.ho_so.aggregate(m=models.Max(truong))["m"]
        return (lon_nhat or 0) + 1

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa phông.")


class DotNopLuu(models.Model):
    class TrangThai(models.TextChoices):
        NHAP = "NHAP", "Đơn vị đang lập"
        CHO_TIEP_NHAN = "CHO_TIEP_NHAN", "Chờ lưu trữ tiếp nhận"
        DA_TIEP_NHAN = "DA_TIEP_NHAN", "Đã tiếp nhận"

    don_vi = models.ForeignKey("to_chuc.DonVi", verbose_name="Đơn vị giao nộp", on_delete=models.PROTECT,
                               related_name="dot_nop_luu")
    can_cu = models.CharField("Căn cứ", max_length=500, blank=True, help_text="Quyết định, kế hoạch thu nộp…")
    ghi_chu = models.TextField("Ghi chú", blank=True)
    trang_thai = models.CharField(max_length=20, choices=TrangThai.choices, default=TrangThai.NHAP)
    nguoi_lap = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    ngay_tao = models.DateTimeField(auto_now_add=True)
    nguoi_gui = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True,
                                  blank=True)
    thoi_diem_gui = models.DateTimeField(null=True, blank=True)
    ly_do_tra_lai = models.TextField("Lý do trả lại gần nhất", blank=True)
    nguoi_tiep_nhan = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+",
                                        null=True, blank=True)
    thoi_diem_tiep_nhan = models.DateTimeField(null=True, blank=True)
    ban_quet = models.FileField("Bản quét M04, M05 đã ký (PDF)", upload_to="nop_luu/", blank=True)

    class Meta:
        verbose_name = "Đợt nộp lưu"
        verbose_name_plural = "Đợt nộp lưu"
        ordering = ["-ngay_tao", "-id"]
        default_permissions = ()

    def __str__(self):
        return f"Đợt nộp lưu số {self.pk} - {self.don_vi.ten}"

    @property
    def sua_duoc(self):
        return self.trang_thai == self.TrangThai.NHAP

    def ho_so_hieu_luc(self):
        return self.ho_so.exclude(trang_thai=HoSo.TrangThai.HUY_NHAP)

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa đợt nộp lưu.")


class DotNhapKho(models.Model):
    class TrangThai(models.TextChoices):
        NHAP = "NHAP", "Đang lập"
        DA_NHAP_KHO = "DA_NHAP_KHO", "Đã nhập kho"

    nguoi_ban_giao = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Cán bộ lưu trữ bàn giao",
                                       on_delete=models.PROTECT, related_name="+")
    nguoi_nhan = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Người quản lý kho nhận",
                                   on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    tinh_trang = models.CharField("Tình trạng hồ sơ, tài liệu", max_length=500, blank=True)
    ghi_chu = models.TextField("Ghi chú", blank=True)
    trang_thai = models.CharField(max_length=20, choices=TrangThai.choices, default=TrangThai.NHAP)
    ngay_tao = models.DateTimeField(auto_now_add=True)
    thoi_diem_nhap_kho = models.DateTimeField(null=True, blank=True)
    ban_quet = models.FileField("Bản quét M06, M07 đã ký (PDF)", upload_to="nhap_kho/", blank=True)

    class Meta:
        verbose_name = "Đợt nhập kho"
        verbose_name_plural = "Đợt nhập kho"
        ordering = ["-ngay_tao", "-id"]
        default_permissions = ()

    def __str__(self):
        return f"Đợt nhập kho số {self.pk}"

    @property
    def kiem_nhiem(self):
        return self.nguoi_nhan_id == self.nguoi_ban_giao_id

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa đợt nhập kho.")


class HoSo(models.Model):
    class TrangThai(models.TextChoices):
        NHAP = "NHAP", "Đơn vị đang lập"
        CHO_TIEP_NHAN = "CHO_TIEP_NHAN", "Chờ lưu trữ tiếp nhận"
        DA_NOP_LUU = "DA_NOP_LUU", "Đã nộp lưu, chưa vào kho"
        TRONG_KHO = "TRONG_KHO", "Trong kho"
        CHO_HUY = "CHO_HUY", "Đã có quyết định hủy, chờ tiêu hủy"
        DA_HUY = "DA_HUY", "Đã tiêu hủy"
        DA_CHUYEN_DI = "DA_CHUYEN_DI", "Đã chuyển ra kho, chi nhánh khác"
        HUY_NHAP = "HUY_NHAP", "Đã hủy nháp"

    class HinhThuc(models.TextChoices):
        GIAY = "GIAY", "Giấy"
        DIEN_TU = "DIEN_TU", "Điện tử"

    class Nguon(models.TextChoices):
        NOP_LUU = "NOP_LUU", "Nộp lưu trên hệ thống"
        DU_LIEU_CU = "DU_LIEU_CU", "Nhập dữ liệu cũ"

    don_vi = models.ForeignKey("to_chuc.DonVi", verbose_name="Đơn vị hình thành hồ sơ", on_delete=models.PROTECT,
                               related_name="ho_so")
    ma = models.CharField("Ký hiệu thông tin (mã hồ sơ)", max_length=60, blank=True,
                          help_text="Bắt buộc khi nộp lưu; sổ cũ không có thì để trống.")
    loai_ho_so = models.ForeignKey("danh_muc.LoaiHoSo", verbose_name="Loại hồ sơ theo danh mục",
                                   on_delete=models.PROTECT, null=True, blank=True, related_name="ho_so")
    tieu_de = models.TextField("Tiêu đề hồ sơ")
    ngay_mo = models.DateField("Ngày mở", null=True, blank=True)
    thoi_gian_bat_dau = models.CharField("Thời gian bắt đầu", max_length=10, blank=True,
                                         validators=[kiem_tra_thoi_gian])
    thoi_gian_ket_thuc = models.CharField("Thời gian kết thúc", max_length=10, blank=True,
                                          validators=[kiem_tra_thoi_gian])
    nam_ket_thuc = models.PositiveSmallIntegerField(editable=False, null=True)
    hinh_thuc = models.CharField("Hình thức", max_length=10, choices=HinhThuc.choices, default=HinhThuc.GIAY)
    so_to_trang = models.PositiveIntegerField("Số tờ (giấy) / số trang (điện tử)", null=True, blank=True)
    tap_so = models.PositiveSmallIntegerField("Tập số", null=True, blank=True,
                                              help_text="Hồ sơ dày quá 5 cm tách thành nhiều tập (QT 2719 Điều 5).")
    tong_so_tap = models.PositiveSmallIntegerField("Tổng số tập", null=True, blank=True)
    ghi_chu = models.TextField("Ghi chú", blank=True)
    # Thời hạn chụp lại tại thời điểm lập; danh mục đổi sau này không làm đổi thời hạn hồ sơ đã lập.
    thoi_han_loai = models.CharField("Loại thời hạn", max_length=20, editable=False)
    thoi_han_so_nam = models.PositiveSmallIntegerField(null=True, editable=False)
    thoi_han_hien_thi = models.CharField("Thời hạn bảo quản", max_length=300, editable=False)
    # Căn cứ ghi khi cán bộ lưu trữ sửa thời hạn (mục danh mục, bìa hồ sơ, văn bản...). Xem apps.ho_so.thoi_han.
    thoi_han_can_cu = models.CharField("Căn cứ thời hạn", max_length=300, blank=True, editable=False)
    phong = models.ForeignKey(Phong, verbose_name="Phông", on_delete=models.PROTECT, null=True, blank=True,
                              related_name="ho_so")
    so_quan_ly = models.PositiveIntegerField("Số quản lý hồ sơ", null=True, blank=True)
    ho_so_so = models.PositiveIntegerField("Hồ sơ số", null=True, blank=True)
    trang_thai = models.CharField(max_length=20, choices=TrangThai.choices, default=TrangThai.NHAP)
    nguon = models.CharField(max_length=20, choices=Nguon.choices, default=Nguon.NOP_LUU)
    dot_nop_luu = models.ForeignKey(DotNopLuu, on_delete=models.PROTECT, null=True, blank=True, related_name="ho_so")
    dot_nhap_kho = models.ForeignKey(DotNhapKho, on_delete=models.PROTECT, null=True, blank=True,
                                     related_name="ho_so")
    hop = models.ForeignKey("kho.Hop", verbose_name="Hộp/cặp/bìa", on_delete=models.PROTECT, null=True, blank=True,
                            related_name="ho_so")
    # Hồ sơ để rời (nguyên cục, không bỏ vào hộp/cặp/bìa) đặt thẳng trên một vị trí, thường là tầng kệ.
    # Mỗi hồ sơ trong kho có đúng một nơi đặt: hoặc trong hộp/cặp/bìa, hoặc để rời tại vị trí.
    vi_tri = models.ForeignKey("kho.ViTri", verbose_name="Để rời tại vị trí", on_delete=models.PROTECT, null=True,
                               blank=True, related_name="ho_so_de_roi")
    # Chỉ dùng cho dữ liệu nhập từ sổ cũ: giữ nguyên văn để đối chiếu, không tự sửa.
    so_cu_thoi_gian = models.CharField("Thời gian bắt đầu - kết thúc (sổ cũ)", max_length=200, blank=True)
    so_cu_ngay_ket_thuc = models.CharField("Ngày công việc kết thúc (sổ cũ)", max_length=100, blank=True)
    so_cu_vi_tri = models.CharField("Hộp/cặp, giá (sổ cũ)", max_length=200, blank=True)
    so_cu_ngay_nhap = models.DateField("Ngày nhập kho (sổ cũ)", null=True, blank=True)
    so_cu_nguon = models.CharField("Nguồn (tệp, trang tính, dòng)", max_length=300, blank=True)
    # Chuỗi không dấu, chữ thường để tìm "bao cao" ra "Báo cáo". Tự tính khi lưu.
    tim_kiem = models.TextField(editable=False, default="")
    can_ra_soat = models.TextField("Điểm cần rà soát", blank=True,
                                   help_text="Còn nội dung nghĩa là hồ sơ cần cán bộ lưu trữ kiểm tra lại.")
    nguoi_tao = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    ngay_tao = models.DateTimeField(auto_now_add=True)
    ngay_cap_nhat = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Hồ sơ"
        verbose_name_plural = "Hồ sơ"
        ordering = ["phong", "ho_so_so", "id"]
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(fields=["phong", "ho_so_so"], name="ho_so_so_duy_nhat_trong_phong",
                                    condition=Q(ho_so_so__isnull=False)),
            models.UniqueConstraint(fields=["phong", "so_quan_ly"], name="so_quan_ly_duy_nhat_trong_phong",
                                    condition=Q(so_quan_ly__isnull=False)),
            models.CheckConstraint(name="trong_kho_phai_co_noi_dat",
                                   condition=~Q(trang_thai="TRONG_KHO") | Q(hop__isnull=False)
                                   | Q(vi_tri__isnull=False)),
            models.CheckConstraint(name="khong_vua_trong_hop_vua_de_roi",
                                   condition=Q(hop__isnull=True) | Q(vi_tri__isnull=True)),
        ]
        indexes = [models.Index(fields=["don_vi", "ma"])]

    @property
    def nam_het_han(self):
        """Năm đầu tiên hồ sơ được đưa vào danh sách xét hủy; None nếu hệ thống không tự tính được.

        QĐ 424 Đ9 k3: thời hạn tính theo năm kể từ năm kết thúc công việc. Cách tính năm đủ hạn do chi nhánh
        xác nhận 02/12/2026 (settings.HO_SO_HET_HAN_CONG_THEM_NAM, mặc định 1: kết thúc 2015, 10 năm -> 2026).
        """
        from django.conf import settings as st

        if self.thoi_han_loai != "SO_NAM" or not self.thoi_han_so_nam or not self.nam_ket_thuc or self.can_ra_soat:
            return None
        return self.nam_ket_thuc + self.thoi_han_so_nam + st.HO_SO_HET_HAN_CONG_THEM_NAM

    def __str__(self):
        so = f"số {self.ho_so_so}" if self.ho_so_so else self.ma
        return f"Hồ sơ {so}: {self.tieu_de[:60]}"

    @property
    def vi_tri_thuc(self):
        """Vị trí kho nơi hồ sơ đang nằm: vị trí của hộp/cặp/bìa, hoặc vị trí để rời."""
        if self.hop_id:
            return self.hop.vi_tri
        return self.vi_tri

    @property
    def ma_noi_dat(self):
        """Ngắn gọn cho bảng: số hộp/cặp/bìa, hoặc 'để rời <mã tầng kệ>'."""
        if self.hop_id:
            return self.hop.ma
        if self.vi_tri_id:
            return f"để rời {self.vi_tri.ma}"
        return ""

    @property
    def noi_dat(self):
        """Chuỗi hiển thị: 'Hộp số X · VH-D01-K01-T01' hoặc 'Để rời · VH-D01-K01-T01'."""
        if self.hop_id:
            return f"{self.hop.get_loai_display()} số {self.hop.ma} · {self.hop.vi_tri.ma}"
        if self.vi_tri_id:
            return f"Để rời · {self.vi_tri.ma}"
        return ""

    @property
    def so_tap_hien_thi(self):
        return f"Tập {self.tap_so}/{self.tong_so_tap}" if self.tap_so else ""

    def gan_thoi_han_tu_danh_muc(self):
        lh = self.loai_ho_so
        self.thoi_han_loai = lh.loai_thoi_han
        self.thoi_han_so_nam = lh.so_nam
        self.thoi_han_hien_thi = lh.thoi_han_hien_thi

    def clean(self):
        super().clean()
        self.ma = (self.ma or "").strip()
        if self.don_vi_id and self.ma:
            trung = HoSo.objects.filter(don_vi_id=self.don_vi_id, ma__iexact=self.ma).exclude(pk=self.pk).exclude(
                trang_thai=self.TrangThai.HUY_NHAP)
            if trung.exists():
                raise ValidationError({"ma": "Mã hồ sơ đã có trong đơn vị này."})
        nb, nk = nam_cua(self.thoi_gian_bat_dau), nam_cua(self.thoi_gian_ket_thuc)
        if nb and nk and nk < nb:
            raise ValidationError({"thoi_gian_ket_thuc": "Thời gian kết thúc trước thời gian bắt đầu."})
        if (self.tap_so is None) != (self.tong_so_tap is None):
            raise ValidationError({"tong_so_tap": "Ghi cả tập số và tổng số tập, hoặc để trống cả hai."})
        if self.tap_so and self.tong_so_tap and self.tap_so > self.tong_so_tap:
            raise ValidationError({"tap_so": "Tập số lớn hơn tổng số tập."})

    def tinh_tim_kiem(self):
        from apps.danh_muc.dich_vu import _khong_dau

        self.tim_kiem = " ".join(_khong_dau(x) for x in (self.ma, self.tieu_de, self.ghi_chu) if x)

    def save(self, *args, **kwargs):
        self.tinh_tim_kiem()
        if self.thoi_gian_ket_thuc or self.nguon != self.Nguon.DU_LIEU_CU:
            self.nam_ket_thuc = nam_cua(self.thoi_gian_ket_thuc)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa hồ sơ.")
