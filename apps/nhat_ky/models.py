from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class NhatKyQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError("Nhật ký hệ thống không cho phép sửa.")

    def delete(self):
        raise ValidationError("Nhật ký hệ thống không cho phép xóa.")


class NhatKyHeThong(models.Model):
    """Nhật ký thao tác. Chỉ được thêm mới.

    Ba lớp bảo vệ: (1) model và queryset chặn sửa/xóa; (2) trigger PostgreSQL
    từ chối UPDATE, DELETE, TRUNCATE; (3) mỗi dòng mang mã băm nối với dòng trước,
    nên chỉnh sửa trực tiếp trong CSDL sẽ bị phát hiện khi kiểm tra chuỗi.
    """

    class HanhDong(models.TextChoices):
        DANG_NHAP = "DANG_NHAP", "Đăng nhập"
        DANG_NHAP_SAI = "DANG_NHAP_SAI", "Đăng nhập sai"
        TAM_KHOA = "TAM_KHOA", "Tạm khóa do sai mật khẩu"
        DANG_XUAT = "DANG_XUAT", "Đăng xuất"
        DOI_MAT_KHAU = "DOI_MAT_KHAU", "Đổi mật khẩu"
        DAT_LAI_MAT_KHAU = "DAT_LAI_MAT_KHAU", "Đặt lại mật khẩu"
        TAO = "TAO", "Tạo mới"
        SUA = "SUA", "Sửa"
        XOA = "XOA", "Xóa"
        XEM = "XEM", "Xem"
        TU_CHOI = "TU_CHOI", "Bị từ chối truy cập"
        KIEM_TRA_NHAT_KY = "KIEM_TRA_NHAT_KY", "Kiểm tra toàn vẹn nhật ký"
        NHAP_DU_LIEU = "NHAP_DU_LIEU", "Nhập dữ liệu từ tệp"
        GHI_NHAN_BAN_HANH = "GHI_NHAN_BAN_HANH", "Ghi nhận ban hành"
        DI_CHUYEN = "DI_CHUYEN", "Di chuyển"
        IN_NHAN = "IN_NHAN", "In nhãn"
        XUAT_DU_LIEU = "XUAT_DU_LIEU", "Xuất dữ liệu"
        THUC_HANH = "THUC_HANH", "Thực hành (bắt đầu, kết thúc kho thử)"

    thoi_gian = models.DateTimeField("Thời gian", db_index=True)
    nguoi_dung = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    ten_dang_nhap = models.CharField("Tên đăng nhập", max_length=150, blank=True)
    dia_chi_ip = models.GenericIPAddressField("Địa chỉ IP", null=True, blank=True)
    hanh_dong = models.CharField("Hành động", max_length=30, choices=HanhDong.choices, db_index=True)
    doi_tuong = models.CharField("Đối tượng", max_length=100, blank=True, db_index=True)
    doi_tuong_id = models.CharField("Mã đối tượng", max_length=64, blank=True)
    mo_ta = models.TextField("Mô tả", blank=True)
    du_lieu_truoc = models.JSONField("Dữ liệu trước", null=True, blank=True)
    du_lieu_sau = models.JSONField("Dữ liệu sau", null=True, blank=True)
    hash_truoc = models.CharField(max_length=64)
    hash = models.CharField(max_length=64, unique=True)

    objects = NhatKyQuerySet.as_manager()

    class Meta:
        verbose_name = "Nhật ký hệ thống"
        verbose_name_plural = "Nhật ký hệ thống"
        ordering = ["-id"]
        default_permissions = ()

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValidationError("Nhật ký hệ thống không cho phép sửa.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Nhật ký hệ thống không cho phép xóa.")
