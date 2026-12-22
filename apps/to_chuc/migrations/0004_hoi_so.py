"""Xây dựng lại cơ cấu theo yêu cầu của chi nhánh ngày 22/12/2026.

Agribank CN Khánh Hòa (4700) là đơn vị chung; dưới có Hội sở và các chi nhánh loại II. Hội sở gồm Ban Giám đốc (cũng là
Ban Giám đốc Agribank CN Khánh Hòa) và các phòng nghiệp vụ.

Tạo đơn vị Hội sở, chuyển mọi đơn vị đang trực thuộc 4700 (trừ chi nhánh loại II) về dưới Hội sở. Chỉ đổi đơn vị cấp
trên: mã, hồ sơ, hộp, phông, tài khoản và phân công giữ nguyên. Chỉ chạy khi CSDL có 4700; chạy lại không đổi gì thêm.
"""
from django.db import migrations

CHI_NHANH_KH = "4700"
MA_HOI_SO = "HOISO"  # không dùng "HS": ô tìm kiếm hiểu mã đơn vị, mà "HS" thường được gõ với nghĩa "hồ sơ"
TEN_BGD_CU, TEN_BGD = "Ban Lãnh đạo", "Ban Giám đốc Chi nhánh Khánh Hòa"


def ap_dung(apps, schema_editor):
    DonVi = apps.get_model("to_chuc", "DonVi")
    goc = DonVi.objects.filter(ma=CHI_NHANH_KH).first()
    if goc is None:
        return
    hoi_so = DonVi.objects.filter(don_vi_cha=goc, loai="HOI_SO").first()
    if hoi_so is None:
        hoi_so = DonVi.objects.create(ma=MA_HOI_SO, ten="Hội sở", loai="HOI_SO", don_vi_cha=goc, thu_tu=0)
    DonVi.objects.filter(don_vi_cha=goc).exclude(loai__in=["CHI_NHANH", "HOI_SO"]).update(don_vi_cha=hoi_so)
    # Chỉ đổi tên khi còn đúng tên cũ, không ghi đè tên người dùng đã sửa.
    DonVi.objects.filter(ma="BLD", ten=TEN_BGD_CU).update(ten=TEN_BGD)


def hoan_tac(apps, schema_editor):
    DonVi = apps.get_model("to_chuc", "DonVi")
    hoi_so = DonVi.objects.filter(ma=MA_HOI_SO, loai="HOI_SO").first()
    if hoi_so is None:
        return
    DonVi.objects.filter(don_vi_cha=hoi_so).update(don_vi_cha=hoi_so.don_vi_cha_id)
    DonVi.objects.filter(ma="BLD", ten=TEN_BGD).update(ten=TEN_BGD_CU)
    DonVi.objects.filter(pk=hoi_so.pk).update(loai="KHAC", con_hieu_luc=False)  # không xóa: có thể đã có liên kết


class Migration(migrations.Migration):
    dependencies = [("to_chuc", "0003_loai_hoi_so")]
    operations = [migrations.RunPython(ap_dung, hoan_tac)]
