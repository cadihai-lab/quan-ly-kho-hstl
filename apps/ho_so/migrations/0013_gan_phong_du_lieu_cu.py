"""Hồ sơ nhập từ sổ cũ (Vĩnh Hiệp, Hòn Rớ...) chưa có phông: gắn vào phông của chi nhánh Khánh Hòa (4700).

Chỉ gắn phông, không đặt số quản lý / hồ sơ số. Chỉ chạy khi xác định được đúng một phông của chi nhánh 4700.
Chạy lại nhiều lần không đổi gì thêm."""
from django.db import migrations


def gan_phong(apps, schema_editor):
    DonVi = apps.get_model("to_chuc", "DonVi")
    Phong = apps.get_model("ho_so", "Phong")
    HoSo = apps.get_model("ho_so", "HoSo")
    goc = DonVi.objects.filter(ma="4700").first()
    if goc is None:
        return
    phong = Phong.objects.filter(don_vi_id=goc.pk).first()
    if phong is None and Phong.objects.count() == 1:
        phong = Phong.objects.first()
    if phong is None:
        return
    # Đơn vị riêng của chi nhánh 4700: chính nó và cấp dưới, không gồm chi nhánh loại II.
    ids, dang_xet = {goc.pk}, [goc.pk]
    while dang_xet:
        con = list(DonVi.objects.filter(don_vi_cha_id__in=dang_xet).exclude(loai="CHI_NHANH")
                   .values_list("id", flat=True))
        con = [i for i in con if i not in ids]
        ids.update(con)
        dang_xet = con
    HoSo.objects.filter(phong__isnull=True, nguon="DU_LIEU_CU", don_vi_id__in=ids,
                        trang_thai__in=["DA_NOP_LUU", "TRONG_KHO"]).update(phong_id=phong.pk)


class Migration(migrations.Migration):
    dependencies = [
        ("ho_so", "0012_dot_nop_luu_da_xoa"),
        ("to_chuc", "0002_co_cau_agribank_khanh_hoa"),
    ]
    operations = [migrations.RunPython(gan_phong, migrations.RunPython.noop)]
