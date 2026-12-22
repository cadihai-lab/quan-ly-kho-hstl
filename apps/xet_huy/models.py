"""Xét hủy tài liệu lưu trữ hết thời hạn, trùng lặp: QT 2719 Điều 13 (mẫu M16–M21), QĐ 424 Điều 9, 17, 18.

Mỗi đợt xét hủy là một "hồ sơ về việc hủy" (QĐ 424 Đ18 k5): không xóa, bảo quản tối thiểu 20 năm kể từ ngày hủy.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class DotXetHuy(models.Model):
    class TrangThai(models.TextChoices):
        LAP_DANH_MUC = "LAP_DANH_MUC", "Lưu trữ đang lập danh mục (M16, M17)"
        HOI_DONG = "HOI_DONG", "Đã trình, Hội đồng đang xem xét"
        DA_HOP = "DA_HOP", "Hội đồng đã họp, chờ quyết định hủy"
        DA_QUYET_DINH = "DA_QUYET_DINH", "Đã có quyết định hủy, chờ bàn giao"
        DA_BAN_GIAO = "DA_BAN_GIAO", "Đã bàn giao, chờ biên bản hủy"
        HOAN_TAT = "HOAN_TAT", "Đã hủy xong"
        DUNG = "DUNG", "Dừng, không hủy"

    ten = models.CharField("Tên đợt", max_length=255, help_text="Ví dụ: Xét hủy tài liệu hết thời hạn năm 2026")
    nam_xet = models.PositiveSmallIntegerField("Năm xét hủy",
                                               help_text="Dùng để tính hồ sơ đã hết thời hạn bảo quản.")
    chi_nhanh = models.ForeignKey("to_chuc.DonVi", verbose_name="Chi nhánh", on_delete=models.PROTECT, null=True,
                                  blank=True, related_name="+", limit_choices_to={"loai": "CHI_NHANH"},
                                  help_text="Mỗi đợt xét hủy thuộc về một chi nhánh; chỉ hồ sơ và người của chi "
                                            "nhánh đó làm được. Để trống ở đợt cũ lập trước khi tách theo chi nhánh.")
    phong = models.ForeignKey("ho_so.Phong", verbose_name="Phông", on_delete=models.PROTECT, null=True, blank=True,
                              related_name="+", help_text="Để trống nếu xét hủy tài liệu chưa xếp phông (sổ cũ).")
    ten_phong_khoi = models.CharField("Phông (khối) ghi trên mẫu", max_length=255, blank=True)
    thuoc_doi_tuong_tham_dinh = models.BooleanField(
        "Thuộc đối tượng nộp lưu lịch sử (phải thẩm định)", default=False,
        help_text="QT 2719 Đ13 Bước 3: chi nhánh gửi Sở Nội vụ tỉnh thẩm định trước khi ra quyết định hủy.")
    # M17 Bản thuyết minh
    tm_hinh_thanh = models.TextField("1. Sự hình thành khối tài liệu", blank=True)
    tm_tong_so_xac_dinh = models.CharField("Tổng số tài liệu đưa ra xác định lại giá trị", max_length=100,
                                           blank=True)
    tm_tong_so_chinh_ly = models.CharField("Tổng số tài liệu giấy đưa ra chỉnh lý", max_length=100, blank=True)
    tm_thoi_gian = models.CharField("3. Thời gian bắt đầu và kết thúc của khối tài liệu", max_length=200, blank=True)
    tm_nhom_het_han = models.TextField("II.1. Nhóm tài liệu hết thời hạn lưu trữ", blank=True,
                                       help_text="Gồm những tài liệu gì? Nội dung về vấn đề gì? Tác giả? Thời gian?")
    tm_nhom_trung_lap = models.TextField("II.2. Nhóm tài liệu trùng lặp", blank=True)
    tm_nhom_khac = models.TextField("II.3. Các nhóm tài liệu khác (nếu có)", blank=True,
                                    help_text="Tài liệu có tình trạng vật lý kém không thể phục hồi…")
    # Hội đồng (QĐ 424 Đ17)
    qd_hoi_dong_so = models.CharField("Số, ngày quyết định thành lập Hội đồng", max_length=150, blank=True)
    # Họp Hội đồng (M18)
    ngay_hop = models.DateTimeField("Thời gian họp Hội đồng", null=True, blank=True)
    noi_hop = models.CharField("Địa điểm họp", max_length=255, blank=True)
    can_cu_hop = models.CharField("Căn cứ (biên bản họp)", max_length=500, blank=True)
    y_kien_hop = models.TextField("Ý kiến các thành viên", blank=True,
                                  help_text="Ý kiến khác nhau phải được ghi vào biên bản (QĐ 424 Đ17 k4).")
    bieu_quyet = models.CharField("Tỷ lệ nhất trí (…/…)", max_length=20, blank=True)
    tong_hop_luc = models.DateTimeField("Tổng hợp ý kiến thành viên lúc", null=True, blank=True, editable=False)
    # Thẩm định
    tham_dinh_so = models.CharField("Số, ngày văn bản thẩm định / cho ý kiến", max_length=200, blank=True)
    # Quyết định hủy (M19)
    qd_huy_so = models.CharField("Số quyết định hủy", max_length=60, blank=True)
    qd_huy_ngay = models.DateField("Ngày quyết định hủy", null=True, blank=True)
    qd_huy_nguoi_ky = models.CharField("Người ký quyết định (họ tên, chức vụ)", max_length=200, blank=True)
    # Bàn giao (M20)
    ban_giao_ngay = models.DateField("Ngày bàn giao", null=True, blank=True)
    ban_giao_ben_giao = models.TextField("Bên giao (lưu trữ hiện hành): họ tên, chức vụ", blank=True)
    ban_giao_ben_nhan = models.TextField("Bên nhận (đại diện Hội đồng): họ tên, chức vụ", blank=True)
    # Hủy (M21)
    huy_ngay = models.DateField("Ngày hủy", null=True, blank=True)
    huy_noi = models.CharField("Nơi tiêu hủy", max_length=255, blank=True)
    huy_phuong_phap = models.CharField("Phương pháp hủy", max_length=255, blank=True,
                                       help_text="Ví dụ: nghiền bột giấy, cắt nhỏ…")
    huy_thanh_phan = models.TextField("Thành phần tham gia hủy (mỗi dòng: họ tên - đơn vị)", blank=True)

    trang_thai = models.CharField(max_length=20, choices=TrangThai.choices, default=TrangThai.LAP_DANH_MUC)
    ly_do_dung = models.TextField("Lý do dừng", blank=True)
    nguoi_lap = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    ngay_tao = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Đợt xét hủy tài liệu"
        verbose_name_plural = "Đợt xét hủy tài liệu"
        ordering = ["-ngay_tao", "-id"]
        default_permissions = ()

    def __str__(self):
        return f"Đợt xét hủy số {self.pk} - {self.ten}"

    @property
    def dang_mo(self):
        return self.trang_thai not in (self.TrangThai.HOAN_TAT, self.TrangThai.DUNG)

    @property
    def ten_phong_in(self):
        return self.ten_phong_khoi or (self.phong.ten if self.phong_id else "")

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa hồ sơ về việc hủy tài liệu (QĐ 424 Đ18 k5).")


class DongDanhMuc(models.Model):
    """Một dòng của Danh mục tài liệu hết thời hạn lưu trữ, trùng lặp (M16)."""

    class LyDo(models.TextChoices):
        HET_HAN = "HET_HAN", "Hết thời hạn lưu trữ"
        TRUNG_LAP = "TRUNG_LAP", "Trùng lặp"

    dot = models.ForeignKey(DotXetHuy, on_delete=models.PROTECT, related_name="dong")
    ho_so = models.ForeignKey("ho_so.HoSo", on_delete=models.PROTECT, related_name="dong_xet_huy")
    ly_do = models.CharField("Lý do hủy", max_length=20, choices=LyDo.choices)
    tu_dong = models.BooleanField("Hệ thống tính là đã hết hạn", default=False, editable=False)
    giai_trinh = models.TextField("Giải trình của lưu trữ", blank=True,
                                  help_text="Bắt buộc khi hệ thống không tự xác định được hồ sơ đã hết hạn, "
                                            "hoặc khi lý do là trùng lặp (ghi trùng với hồ sơ nào).")
    giu_lai = models.BooleanField("Hội đồng đề nghị giữ lại", default=False)
    y_kien_hoi_dong = models.TextField("Ý kiến Hội đồng / ghi chú", blank=True)
    da_huy = models.BooleanField(default=False, editable=False)
    nguoi_them = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    ngay_them = models.DateTimeField(auto_now_add=True)
    con_trong_danh_muc = models.BooleanField(default=True, editable=False,
                                             help_text="False khi lưu trữ bỏ ra khỏi danh mục lúc đang lập.")

    class Meta:
        verbose_name = "Dòng danh mục tài liệu hết thời hạn, trùng lặp"
        verbose_name_plural = "Danh mục tài liệu hết thời hạn, trùng lặp (M16)"
        ordering = ["dot", "id"]
        default_permissions = ()

    def __str__(self):
        return f"{self.ho_so} ({self.get_ly_do_display()})"

    def delete(self, *args, **kwargs):
        raise ValidationError("Không xóa dòng danh mục; bỏ ra khỏi danh mục khi đang lập.")


class ThanhVienHoiDong(models.Model):
    class VaiTro(models.TextChoices):
        CHU_TICH = "CHU_TICH", "Chủ tịch Hội đồng"
        UY_VIEN = "UY_VIEN", "Ủy viên"
        THU_KY = "THU_KY", "Thư ký Hội đồng"

    dot = models.ForeignKey(DotXetHuy, on_delete=models.PROTECT, related_name="thanh_vien")
    ho_ten = models.CharField("Họ và tên", max_length=150)
    chuc_vu = models.CharField("Chức vụ, đơn vị", max_length=255)
    vai_tro = models.CharField("Vai trò trong Hội đồng", max_length=10, choices=VaiTro.choices)
    nguoi_dung = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Tài khoản", on_delete=models.PROTECT,
                                   null=True, blank=True, related_name="hoi_dong_xet_huy",
                                   help_text="Gắn tài khoản thì thành viên tự xem danh mục và cho ý kiến. Để trống nếu "
                                             "người đó chưa có tài khoản: lưu trữ ghi theo phiếu ý kiến giấy.")
    y_kien_chung = models.TextField("Ý kiến khác", blank=True)
    gui_luc = models.DateTimeField("Đã cho ý kiến lúc", null=True, blank=True, editable=False)
    nguoi_ghi = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Người ghi ý kiến", on_delete=models.PROTECT,
                                  null=True, blank=True, related_name="+", editable=False)
    con_hieu_luc = models.BooleanField(default=True, editable=False)

    class Meta:
        verbose_name = "Thành viên Hội đồng xét hủy"
        verbose_name_plural = "Thành viên Hội đồng xét hủy"
        ordering = ["dot", "vai_tro", "id"]
        default_permissions = ()
        constraints = [models.UniqueConstraint(fields=["dot", "nguoi_dung"], condition=models.Q(con_hieu_luc=True),
                                               name="xet_huy_mot_tai_khoan_mot_thanh_vien")]

    def __str__(self):
        return f"{self.ho_ten} - {self.get_vai_tro_display()}"

    def delete(self, *args, **kwargs):
        raise ValidationError("Không xóa thành viên; đánh dấu không còn hiệu lực khi nhập nhầm.")


class YKienGiuLai(models.Model):
    """Hồ sơ mà một thành viên Hội đồng đề nghị giữ lại. Hồ sơ không có dòng ở đây là thành viên đồng ý hủy.

    Thành viên đổi ý thì đặt giu_lai = False, không xóa dòng (hồ sơ về việc hủy, QĐ 424 Đ18 k5)."""

    thanh_vien = models.ForeignKey(ThanhVienHoiDong, on_delete=models.PROTECT, related_name="y_kien")
    dong = models.ForeignKey(DongDanhMuc, on_delete=models.PROTECT, related_name="y_kien")
    giu_lai = models.BooleanField("Đề nghị giữ lại", default=True)
    ly_do = models.TextField("Lý do")

    class Meta:
        verbose_name = "Ý kiến giữ lại của thành viên Hội đồng"
        verbose_name_plural = "Ý kiến giữ lại của thành viên Hội đồng"
        ordering = ["thanh_vien", "dong"]
        default_permissions = ()
        constraints = [models.UniqueConstraint(fields=["thanh_vien", "dong"], name="xet_huy_mot_y_kien_mot_dong")]

    def __str__(self):
        return f"{self.thanh_vien.ho_ten}: {'giữ lại' if self.giu_lai else 'đồng ý hủy'} {self.dong.ho_so}"

    def delete(self, *args, **kwargs):
        raise ValidationError("Không xóa ý kiến của thành viên Hội đồng.")


class TepDot(models.Model):
    """Bản quét các văn bản trong hồ sơ về việc hủy (QĐ 424 Đ18 k5). Tải lại thì giữ bản cũ."""

    class Loai(models.TextChoices):
        M16 = "M16", "Danh mục tài liệu hết thời hạn, trùng lặp (M16) đã ký"
        M17 = "M17", "Bản thuyết minh (M17) đã ký"
        QD_HOI_DONG = "QD_HOI_DONG", "Quyết định thành lập Hội đồng xét hủy"
        M18 = "M18", "Biên bản họp Hội đồng (M18) đã ký"
        DE_NGHI_THAM_DINH = "DE_NGHI_THAM_DINH", "Văn bản đề nghị thẩm định"
        THAM_DINH = "THAM_DINH", "Văn bản thẩm định, cho ý kiến của cấp có thẩm quyền"
        M19 = "M19", "Quyết định hủy (M19) đã ký, đóng dấu"
        M20 = "M20", "Biên bản bàn giao (M20) đã ký"
        M21 = "M21", "Biên bản hủy (M21) đã ký"
        KHAC = "KHAC", "Tài liệu liên quan khác"

    dot = models.ForeignKey(DotXetHuy, on_delete=models.PROTECT, related_name="tep")
    loai = models.CharField(max_length=20, choices=Loai.choices)
    tep = models.FileField(upload_to="xet_huy/%Y/")
    ten_goc = models.CharField(max_length=255, blank=True)
    nguoi_tai = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    thoi_diem = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Tệp hồ sơ hủy tài liệu"
        verbose_name_plural = "Tệp hồ sơ hủy tài liệu"
        ordering = ["dot", "loai", "-thoi_diem"]
        default_permissions = ()

    def delete(self, *args, **kwargs):
        raise ValidationError("Không xóa tệp trong hồ sơ hủy tài liệu.")
