"""Mỗi đợt xét hủy thuộc một chi nhánh (mỗi chi nhánh là một khối riêng).

Đợt đã có: gán chi nhánh nếu mọi hồ sơ trong danh mục cùng một chi nhánh; ngược lại để trống (chỉ tài khoản xem
toàn chi nhánh thấy), không tự đoán.
"""
import django.db.models.deletion
from django.db import migrations, models


def chi_nhanh_cua(don_vi, cache):
    if don_vi.pk in cache:
        return cache[don_vi.pk]
    dv, da_qua = don_vi, set()
    while dv.loai != "CHI_NHANH" and dv.don_vi_cha_id and dv.pk not in da_qua:
        da_qua.add(dv.pk)
        dv = dv.don_vi_cha
    cache[don_vi.pk] = dv.pk
    return dv.pk


def gan_chi_nhanh(apps, schema_editor):
    Dot = apps.get_model("xet_huy", "DotXetHuy")
    Dong = apps.get_model("xet_huy", "DongDanhMuc")
    DonVi = apps.get_model("to_chuc", "DonVi")
    don_vi = {d.pk: d for d in DonVi.objects.all()}
    cache = {}
    for dot in Dot.objects.filter(chi_nhanh__isnull=True):
        ids = set(Dong.objects.filter(dot=dot).values_list("ho_so__don_vi_id", flat=True))
        cn = {chi_nhanh_cua(don_vi[i], cache) for i in ids if i in don_vi}
        if len(cn) == 1:
            Dot.objects.filter(pk=dot.pk).update(chi_nhanh_id=cn.pop())


class Migration(migrations.Migration):
    dependencies = [("xet_huy", "0002_chan_xoa"), ("to_chuc", "0002_co_cau_agribank_khanh_hoa")]
    operations = [
        migrations.AddField(
            model_name="dotxethuy", name="chi_nhanh",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+",
                to="to_chuc.donvi", limit_choices_to={"loai": "CHI_NHANH"}, verbose_name="Chi nhánh",
                help_text="Mỗi đợt xét hủy thuộc về một chi nhánh; chỉ hồ sơ và người của chi nhánh đó làm "
                          "được. "
                          "Để trống ở đợt cũ lập trước khi tách theo chi nhánh.")),
        migrations.RunPython(gan_chi_nhanh, migrations.RunPython.noop),
    ]
