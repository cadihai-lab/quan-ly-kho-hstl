from django.db import models


class ThucHanhPhien(models.Model):
    """Một phiên thực hành đang mở. Bảng này nằm ở kho thật (schema public); dữ liệu thử nằm trong schema riêng
    thuc_hanh_<mã người dùng> và bị xóa khi kết thúc, đăng xuất hoặc quá 12 giờ không dùng."""

    nguoi_dung_id = models.PositiveIntegerField("Mã người dùng", unique=True)
    ma_kich_ban = models.CharField("Tình huống", max_length=40)
    ten_schema = models.CharField("Tên kho thử", max_length=60)
    bat_dau = models.DateTimeField("Bắt đầu", auto_now_add=True)
    cap_nhat = models.DateTimeField("Dùng lần cuối")

    class Meta:
        verbose_name = "Phiên thực hành"
        verbose_name_plural = "Phiên thực hành"
