from django.db import models


class Dot(models.Model):
    """Một đợt kiểm kê tải lên từ phần mềm kho. `goi` không đổi sau khi tạo; kết quả nằm ở SuKien."""

    ma = models.CharField(max_length=10, unique=True)
    ten = models.CharField(max_length=255)
    goi = models.JSONField()
    seq = models.PositiveIntegerField(default=0, help_text="Số thứ tự của thao tác cuối cùng.")
    seq_da_tai = models.PositiveIntegerField(default=0, help_text="Kết quả tải về gần nhất gồm tới thao tác này.")
    dang_mo = models.BooleanField(default=True)
    tao_luc = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class SuKien(models.Model):
    """Một thao tác trên điện thoại. Chỉ thêm, không sửa."""

    dot = models.ForeignKey(Dot, on_delete=models.CASCADE, related_name="su_kien")
    seq = models.PositiveIntegerField()
    ma = models.UUIDField()
    loai = models.CharField(max_length=10)
    khoa = models.CharField(max_length=36)
    d = models.JSONField()
    nguoi = models.CharField(max_length=150)
    luc = models.BigIntegerField(help_text="Mili giây từ 1970, theo giờ máy chủ.")

    class Meta:
        ordering = ["seq"]
        constraints = [models.UniqueConstraint(fields=["dot", "seq"], name="seq_duy_nhat_trong_dot"),
                       models.UniqueConstraint(fields=["dot", "ma"], name="thao_tac_ghi_mot_lan")]
