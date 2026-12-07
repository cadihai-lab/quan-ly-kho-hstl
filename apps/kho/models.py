"""Kho lưu trữ: cây vị trí (Kho > Phòng > Giá > Kệ > Ngăn) và hộp/cặp/bìa tài liệu; hồ sơ có thể để rời trên tầng kệ.
Mã vị trí, mã hộp do người dùng nhập (chi nhánh chưa có quy ước); hệ thống chỉ chặn trùng.
Sức chứa tính theo số hộp. Không xóa vị trí, hộp: chỉ ngừng sử dụng.
"""
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class ViTri(models.Model):
    class Loai(models.TextChoices):
        KHO = "KHO", "Kho"
        PHONG = "PHONG", "Phòng"
        GIA = "GIA", "Giá"
        KE = "KE", "Kệ"
        NGAN = "NGAN", "Ngăn"

    ma = models.CharField("Mã vị trí", max_length=50, unique=True)
    ten = models.CharField("Tên", max_length=200)
    loai = models.CharField("Loại", max_length=10, choices=Loai.choices)
    vi_tri_cha = models.ForeignKey("self", verbose_name="Thuộc", null=True, blank=True, on_delete=models.PROTECT,
                                   related_name="vi_tri_con")
    kho = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="+",
                            editable=False, help_text="Kho gốc (tự tính).")
    don_vi_quan_ly = models.ForeignKey("to_chuc.DonVi", verbose_name="Đơn vị quản lý kho", null=True, blank=True,
                                       on_delete=models.PROTECT, help_text="Chỉ nhập ở cấp Kho.")
    ten_phong = models.CharField("Tên phông lưu trữ", max_length=255, blank=True,
                                 help_text="Chỉ nhập ở cấp Kho; in trên nhãn hộp M08.")
    suc_chua_hop = models.PositiveIntegerField("Sức chứa (số hộp)", null=True, blank=True,
                                               help_text="Để trống nếu không giới hạn ở cấp này.")
    con_su_dung = models.BooleanField("Đang sử dụng", default=True)
    ghi_chu = models.CharField("Ghi chú", max_length=500, blank=True)
    so_do = models.JSONField("Sơ đồ mặt bằng", null=True, blank=True, editable=False,
                             help_text="Chỉ ở cấp Kho. Nạp bằng lệnh nap_so_do, đã kiểm tra hợp lệ (dich_vu.kiem_tra_so_do).")
    ngay_tao = models.DateTimeField(auto_now_add=True)
    ngay_cap_nhat = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Vị trí kho"
        verbose_name_plural = "Vị trí kho"
        ordering = ["ma"]
        default_permissions = ()

    def __str__(self):
        return f"{self.get_loai_display()} {self.ten} ({self.ma})"

    def ds_to_tien(self):
        ds, nut, da_qua = [], self.vi_tri_cha, set()
        while nut is not None and nut.pk not in da_qua:
            da_qua.add(nut.pk)
            ds.append(nut)
            nut = nut.vi_tri_cha
        return ds

    def ds_id_hau_due(self):
        ket_qua, bien = set(), [self.pk]
        while bien:
            con = list(ViTri.objects.filter(vi_tri_cha_id__in=bien).values_list("id", flat=True))
            con = [i for i in con if i not in ket_qua]
            ket_qua.update(con)
            bien = con
        return ket_qua

    @property
    def ten_ngan(self):
        """Tên để hiện trong danh sách con: bỏ phần " - K01 - D01" thừa, không kèm mã."""
        return self.ten.split(" - ")[0].strip() or self.ten

    @property
    def duong_dan(self):
        return " › ".join(v.ten for v in reversed([self, *self.ds_to_tien()]))

    def so_hop(self):
        return Hop.objects.filter(con_su_dung=True, vi_tri_id__in={self.pk} | self.ds_id_hau_due()).count()

    def clean(self):
        super().clean()
        self.ma = (self.ma or "").strip().upper()
        if ViTri.objects.filter(ma__iexact=self.ma).exclude(pk=self.pk).exists():
            raise ValidationError({"ma": "Mã vị trí đã tồn tại."})
        if self.loai == self.Loai.KHO:
            if self.vi_tri_cha_id:
                raise ValidationError({"vi_tri_cha": "Kho là cấp cao nhất, không thuộc vị trí nào."})
        else:
            if not self.vi_tri_cha_id:
                raise ValidationError({"vi_tri_cha": "Phải chọn vị trí cấp trên."})
            if self.don_vi_quan_ly_id or self.ten_phong:
                raise ValidationError("Đơn vị quản lý và tên phông chỉ nhập ở cấp Kho.")
            if self.pk and (self.vi_tri_cha_id == self.pk or self.vi_tri_cha_id in self.ds_id_hau_due()):
                raise ValidationError({"vi_tri_cha": "Không thể đặt vị trí vào chính nó hoặc cấp dưới của nó."})
            cha = self.vi_tri_cha
            if not cha.con_su_dung and self.con_su_dung:
                raise ValidationError({"vi_tri_cha": "Vị trí cấp trên đã ngừng sử dụng."})
        if self.suc_chua_hop is not None and self.pk:
            dang_co = self.so_hop()
            if self.suc_chua_hop < dang_co:
                raise ValidationError({"suc_chua_hop": f"Đang có {dang_co} hộp, sức chứa không được nhỏ hơn."})

    def save(self, *args, **kwargs):
        to_tien = self.ds_to_tien()
        self.kho = to_tien[-1] if to_tien else None
        super().save(*args, **kwargs)
        if self.kho_id is None:
            ViTri.objects.filter(pk__in=self.ds_id_hau_due()).update(kho=self)
        else:
            ViTri.objects.filter(pk__in=self.ds_id_hau_due()).update(kho=self.kho_id)

    @property
    def kho_goc(self):
        return self if self.kho_id is None else self.kho

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa vị trí kho. Hãy chuyển sang ngừng sử dụng.")


class Hop(models.Model):
    class Loai(models.TextChoices):
        HOP = "HOP", "Hộp"
        CAP = "CAP", "Cặp"
        BIA = "BIA", "Bìa"

    ma = models.CharField("Số hộp/cặp/bìa", max_length=50, unique=True)
    loai = models.CharField("Loại dụng cụ", max_length=5, choices=Loai.choices, default=Loai.HOP,
                            help_text="QT 2719 mẫu M08: dùng cặp thì nhãn ghi CẶP SỐ (bìa: BÌA SỐ).")
    vi_tri = models.ForeignKey(ViTri, verbose_name="Vị trí", on_delete=models.PROTECT, related_name="hop")
    don_vi = models.ForeignKey("to_chuc.DonVi", verbose_name="Đơn vị có tài liệu", on_delete=models.PROTECT,
                               help_text="Tên đơn vị in trên nhãn M08.")
    tu_ho_so = models.CharField("Từ hồ sơ số", max_length=50, blank=True)
    den_ho_so = models.CharField("Đến hồ sơ số", max_length=50, blank=True)
    ghi_chu = models.CharField("Ghi chú", max_length=500, blank=True)
    con_su_dung = models.BooleanField("Đang sử dụng", default=True)
    nguoi_tao = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+",
                                  null=True, blank=True)
    ngay_tao = models.DateTimeField(auto_now_add=True)
    ngay_cap_nhat = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Hộp/cặp/bìa tài liệu"
        verbose_name_plural = "Hộp/cặp/bìa tài liệu"
        ordering = ["ma"]
        default_permissions = ()

    def __str__(self):
        return f"{self.get_loai_display()} số {self.ma}"

    def clean(self):
        super().clean()
        self.ma = (self.ma or "").strip().upper()
        if Hop.objects.filter(ma__iexact=self.ma).exclude(pk=self.pk).exists():
            raise ValidationError({"ma": "Số hộp/cặp/bìa đã tồn tại."})

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa hộp. Hãy chuyển sang ngừng sử dụng.")


class DiChuyenHop(models.Model):
    """Lịch sử đặt và di chuyển hộp. Chỉ ghi thêm."""

    hop = models.ForeignKey(Hop, on_delete=models.PROTECT, related_name="lich_su")
    tu_vi_tri = models.ForeignKey(ViTri, on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    den_vi_tri = models.ForeignKey(ViTri, on_delete=models.PROTECT, related_name="+")
    ly_do = models.CharField("Lý do", max_length=500)
    nguoi_thuc_hien = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    thoi_diem = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Di chuyển hộp"
        verbose_name_plural = "Di chuyển hộp"
        ordering = ["-thoi_diem", "-id"]
        default_permissions = ()

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError("Lịch sử di chuyển không sửa được.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Lịch sử di chuyển không xóa được.")


class SoRaVaoKho(models.Model):
    """Sổ đăng ký ra vào kho (QT 2719 Điều 10 k2, mẫu M09), nhập trên phần mềm theo ghi chú Phụ lục mẫu biểu.

    Chỉ ghi thêm; giờ ra ghi bổ sung một lần khi rời kho. Lãnh đạo duyệt trên hệ thống (xác nhận điện tử, không phải
    chữ ký số); sổ in vẫn chừa chỗ ký tay ở cột (6), (8).
    """

    class TrangThai(models.TextChoices):
        CHO_DUYET = "CHO_DUYET", "Chờ duyệt"
        DA_DUYET = "DA_DUYET", "Đã duyệt"
        TU_CHOI = "TU_CHOI", "Từ chối"

    kho = models.ForeignKey(ViTri, verbose_name="Kho", on_delete=models.PROTECT, related_name="so_ra_vao",
                            limit_choices_to={"loai": "KHO"})
    ngay = models.DateField("Ngày tháng năm")
    gio_vao = models.TimeField("Giờ vào")
    gio_ra = models.TimeField("Giờ ra", null=True, blank=True)
    muc_dich = models.CharField("Mục đích", max_length=500)
    ho_ten = models.CharField("Họ và tên người ra vào kho", max_length=300,
                              help_text="Nhiều người thì ghi cách nhau bằng dấu phẩy.")
    ghi_chu = models.CharField("Ghi chú", max_length=500, blank=True)
    nguoi_ghi = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    thoi_diem_ghi = models.DateTimeField(auto_now_add=True)
    trang_thai = models.CharField("Trạng thái", max_length=20, choices=TrangThai.choices,
                                  default=TrangThai.CHO_DUYET, db_index=True)
    nguoi_duyet = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Lãnh đạo duyệt", null=True, blank=True,
                                    on_delete=models.PROTECT, related_name="+")
    lanh_dao_duyet = models.CharField("Lãnh đạo duyệt: họ và tên, chức danh", max_length=300, blank=True,
                                      help_text="Ghi lại họ tên, chức vụ tại thời điểm duyệt.")
    thoi_diem_duyet = models.DateTimeField("Thời điểm duyệt", null=True, blank=True)
    ly_do_tu_choi = models.CharField("Lý do từ chối", max_length=500, blank=True)
    ma_xac_minh = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    class Meta:
        verbose_name = "Sổ đăng ký ra vào kho (M09)"
        verbose_name_plural = "Sổ đăng ký ra vào kho (M09)"
        ordering = ["ngay", "gio_vao", "id"]
        default_permissions = ()

    def clean(self):
        super().clean()
        if self.kho_id and self.kho.loai != ViTri.Loai.KHO:
            raise ValidationError({"kho": "Chọn kho."})
        if self.gio_ra and self.gio_vao and self.gio_ra < self.gio_vao:
            raise ValidationError({"gio_ra": "Giờ ra trước giờ vào."})

    def delete(self, *args, **kwargs):
        raise ValidationError("Sổ ra vào kho không xóa được.")


class SoBanGiaoChiaKhoa(models.Model):
    """Sổ bàn giao chìa khóa (QT 2719 Điều 9, mẫu M11), nhập trên phần mềm. Chỉ ghi thêm."""

    class Loai(models.TextChoices):
        HANG_NGAY = "HANG_NGAY", "Chìa khóa hàng ngày"
        DU_PHONG = "DU_PHONG", "Chìa khóa dự phòng"

    kho = models.ForeignKey(ViTri, verbose_name="Kho", on_delete=models.PROTECT, related_name="so_chia_khoa",
                            limit_choices_to={"loai": "KHO"})
    thoi_gian = models.DateTimeField("Thời gian bàn giao")
    loai = models.CharField("Loại chìa khóa", max_length=20, choices=Loai.choices)
    ly_do = models.CharField("Lý do bàn giao", max_length=500)
    nguoi_quan_ly_kho = models.CharField("Người quản lý kho (họ tên)", max_length=200)
    nguoi_giu_du_phong = models.CharField("Người giữ chìa khóa dự phòng (họ tên, chức vụ, đơn vị)", max_length=300,
                                          blank=True)
    dia_chi_gui = models.CharField("Địa chỉ gửi chìa khóa dự phòng", max_length=300, blank=True)
    ghi_chu = models.CharField("Ghi chú", max_length=500, blank=True)
    nguoi_ghi = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    thoi_diem_ghi = models.DateTimeField(auto_now_add=True)
    nguoi_nhan = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Tài khoản bên nhận xác nhận", null=True,
                                   blank=True, on_delete=models.PROTECT, related_name="+",
                                   help_text="Bên nhận đăng nhập và bấm Xác nhận. Bỏ trống nếu không có tài khoản.")
    thoi_diem_xac_nhan = models.DateTimeField("Thời điểm bên nhận xác nhận", null=True, blank=True)
    ma_xac_minh = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    class Meta:
        verbose_name = "Sổ bàn giao chìa khóa (M11)"
        verbose_name_plural = "Sổ bàn giao chìa khóa (M11)"
        ordering = ["thoi_gian", "id"]
        default_permissions = ()

    def clean(self):
        super().clean()
        if self.kho_id and self.kho.loai != ViTri.Loai.KHO:
            raise ValidationError({"kho": "Chọn kho."})
        if self.loai == self.Loai.DU_PHONG and not (self.nguoi_giu_du_phong or "").strip():
            raise ValidationError({"nguoi_giu_du_phong": "Bàn giao chìa khóa dự phòng phải ghi người giữ."})
        if self.nguoi_nhan_id and self.nguoi_nhan_id == self.nguoi_ghi_id:
            raise ValidationError({"nguoi_nhan": "Bên nhận phải là người khác người ghi sổ."})

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError("Sổ bàn giao chìa khóa không sửa được.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Sổ bàn giao chìa khóa không xóa được.")
