from django.contrib.auth.models import AbstractUser, UserManager
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class NguoiDung(AbstractUser):
    """Người dùng hệ thống. Không xóa tài khoản; chỉ khóa (is_active = False)."""

    ho_ten = models.CharField("Họ và tên", max_length=150)
    chuc_vu = models.CharField("Chức vụ", max_length=150, blank=True)
    don_vi = models.ForeignKey(
        "to_chuc.DonVi", verbose_name="Đơn vị công tác", null=True, blank=True, on_delete=models.PROTECT
    )
    so_lan_dang_nhap_sai = models.PositiveSmallIntegerField(default=0)
    khoa_den = models.DateTimeField("Tạm khóa đến", null=True, blank=True)
    bat_buoc_doi_mat_khau = models.BooleanField("Phải đổi mật khẩu khi đăng nhập", default=True)

    objects = UserManager()

    class Meta:
        verbose_name = "Người dùng"
        verbose_name_plural = "Người dùng"
        ordering = ["username"]

    def __str__(self):
        return f"{self.ho_ten} ({self.username})" if self.ho_ten else self.username

    def dang_bi_tam_khoa(self):
        return bool(self.khoa_den and self.khoa_den > timezone.now())

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa tài khoản. Hãy khóa tài khoản.")


class Quyen(models.Model):
    """Một quyền thao tác. Danh sách quyền do từng giai đoạn phát triển bổ sung."""

    ma = models.CharField("Mã quyền", max_length=80, unique=True)
    ten = models.CharField("Tên quyền", max_length=255)
    nhom = models.CharField("Nhóm", max_length=80)

    class Meta:
        verbose_name = "Quyền"
        verbose_name_plural = "Quyền"
        ordering = ["nhom", "ma"]
        default_permissions = ()

    def __str__(self):
        return self.ten


class VaiTro(models.Model):
    ma = models.CharField("Mã vai trò", max_length=50, unique=True)
    ten = models.CharField("Tên vai trò", max_length=255)
    mo_ta = models.TextField("Mô tả", blank=True)
    nguon = models.CharField("Căn cứ", max_length=255, blank=True)
    quyen = models.ManyToManyField(Quyen, verbose_name="Quyền", blank=True, related_name="vai_tro")

    class Meta:
        verbose_name = "Vai trò"
        verbose_name_plural = "Vai trò"
        ordering = ["ten"]
        default_permissions = ()

    def __str__(self):
        return self.ten

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa vai trò.")


class PhanCong(models.Model):
    """Giao một vai trò cho một người trong một phạm vi đơn vị, có thời hạn.

    Không xóa phân công: khi thôi giao, ghi ngày kết thúc (den_ngay).
    Phạm vi để trống nghĩa là toàn chi nhánh.
    """

    nguoi_dung = models.ForeignKey(NguoiDung, on_delete=models.PROTECT, related_name="phan_cong")
    vai_tro = models.ForeignKey(VaiTro, on_delete=models.PROTECT, related_name="phan_cong")
    don_vi_pham_vi = models.ForeignKey(
        "to_chuc.DonVi",
        verbose_name="Phạm vi đơn vị",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        help_text="Để trống nếu áp dụng cho toàn chi nhánh.",
    )
    bao_gom_don_vi_con = models.BooleanField("Gồm cả đơn vị cấp dưới", default=True)
    tu_ngay = models.DateField("Từ ngày", default=timezone.localdate)
    den_ngay = models.DateField("Đến ngày", null=True, blank=True)
    van_ban_phan_cong = models.CharField(
        "Văn bản phân công/ủy quyền", max_length=255, blank=True, help_text="Số, ngày văn bản giao nhiệm vụ (nếu có)."
    )
    nguoi_tao = models.ForeignKey(NguoiDung, on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    ngay_tao = models.DateTimeField(auto_now_add=True)
    thoi_diem_ket_thuc = models.DateTimeField("Kết thúc lúc", null=True, blank=True,
                                              help_text="Khi được đặt, phân công hết hiệu lực ngay.")
    nguoi_ket_thuc = models.ForeignKey(NguoiDung, on_delete=models.PROTECT, related_name="+", null=True, blank=True)

    class Meta:
        verbose_name = "Phân công vai trò"
        verbose_name_plural = "Phân công vai trò"
        ordering = ["-tu_ngay", "-id"]
        default_permissions = ()

    def __str__(self):
        pham_vi = self.don_vi_pham_vi.ma if self.don_vi_pham_vi_id else "toàn chi nhánh"
        return f"{self.nguoi_dung.username}: {self.vai_tro.ten} ({pham_vi})"

    def clean(self):
        super().clean()
        if self.den_ngay and self.tu_ngay and self.den_ngay < self.tu_ngay:
            raise ValidationError({"den_ngay": "Ngày kết thúc phải sau hoặc bằng ngày bắt đầu."})

    def con_hieu_luc(self, ngay=None):
        if self.thoi_diem_ket_thuc is not None:
            return False
        ngay = ngay or timezone.localdate()
        return self.tu_ngay <= ngay and (self.den_ngay is None or ngay <= self.den_ngay)

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa phân công. Hãy ghi ngày kết thúc.")
