"""Thành viên Hội đồng xét hủy gắn tài khoản và cho ý kiến trên hệ thống (QĐ 424 Đ17). Chỉ thêm cột, thêm bảng."""
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("xet_huy", "0003_dot_xet_huy_chi_nhanh"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="YKienGiuLai",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "giu_lai",
                    models.BooleanField(default=True, verbose_name="Đề nghị giữ lại"),
                ),
                ("ly_do", models.TextField(verbose_name="Lý do")),
            ],
            options={
                "verbose_name": "Ý kiến giữ lại của thành viên Hội đồng",
                "verbose_name_plural": "Ý kiến giữ lại của thành viên Hội đồng",
                "ordering": ["thanh_vien", "dong"],
                "default_permissions": (),
            },
        ),
        migrations.AddField(
            model_name="dotxethuy",
            name="tong_hop_luc",
            field=models.DateTimeField(
                blank=True,
                editable=False,
                null=True,
                verbose_name="Tổng hợp ý kiến thành viên lúc",
            ),
        ),
        migrations.AddField(
            model_name="thanhvienhoidong",
            name="gui_luc",
            field=models.DateTimeField(
                blank=True, editable=False, null=True, verbose_name="Đã cho ý kiến lúc"
            ),
        ),
        migrations.AddField(
            model_name="thanhvienhoidong",
            name="nguoi_dung",
            field=models.ForeignKey(
                blank=True,
                help_text="Gắn tài khoản thì thành viên tự xem danh mục và cho ý kiến. Để trống nếu người đó chưa có tài khoản: lưu trữ ghi theo phiếu ý kiến giấy.",
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="hoi_dong_xet_huy",
                to=settings.AUTH_USER_MODEL,
                verbose_name="Tài khoản",
            ),
        ),
        migrations.AddField(
            model_name="thanhvienhoidong",
            name="nguoi_ghi",
            field=models.ForeignKey(
                blank=True,
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
                verbose_name="Người ghi ý kiến",
            ),
        ),
        migrations.AddField(
            model_name="thanhvienhoidong",
            name="y_kien_chung",
            field=models.TextField(blank=True, verbose_name="Ý kiến khác"),
        ),
        migrations.AddConstraint(
            model_name="thanhvienhoidong",
            constraint=models.UniqueConstraint(
                condition=models.Q(("con_hieu_luc", True)),
                fields=("dot", "nguoi_dung"),
                name="xet_huy_mot_tai_khoan_mot_thanh_vien",
            ),
        ),
        migrations.AddField(
            model_name="ykiengiulai",
            name="dong",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="y_kien",
                to="xet_huy.dongdanhmuc",
            ),
        ),
        migrations.AddField(
            model_name="ykiengiulai",
            name="thanh_vien",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="y_kien",
                to="xet_huy.thanhvienhoidong",
            ),
        ),
        migrations.AddConstraint(
            model_name="ykiengiulai",
            constraint=models.UniqueConstraint(
                fields=("thanh_vien", "dong"), name="xet_huy_mot_y_kien_mot_dong"
            ),
        ),
        # Chặn xóa ở mức CSDL như các bảng khác của hồ sơ về việc hủy (hàm tạo ở 0002).
        migrations.RunSQL(
            "CREATE TRIGGER xet_huy_ykiengiulai_khong_xoa BEFORE DELETE ON xet_huy_ykiengiulai FOR EACH ROW "
            "EXECUTE FUNCTION xet_huy_chan_xoa();",
            "DROP TRIGGER IF EXISTS xet_huy_ykiengiulai_khong_xoa ON xet_huy_ykiengiulai;",
        ),
    ]
