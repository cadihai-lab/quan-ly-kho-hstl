"""Ghi mục lục văn bản (M02) cho 5 hồ sơ dịch vụ năm 2024 của Phòng KTNQ đặt ở kho Hòn Rớ (HR-D11-K01-T03).

Dữ liệu: du_lieu/muc_luc_ktnq_2024_12122026.json, chép từ ảnh chụp các tờ mục lục người dùng gửi 12/12/2026
(phát hành lại thẻ T5, T6, T12/2024; ngân hàng điện tử T6/2024 và T12/2024 tập 1). Người dùng đồng ý 12/12/2026 đưa
tên, số tài khoản khách hàng vào kho mã (riêng tư). Chỉ thêm dòng mục lục, không sửa thông tin bìa hồ sơ.
Dòng chữ bị cắt hoặc khó đọc trên bản in ghi "Cần dò lại với bản giấy" ở cột ghi chú.

An toàn khi chạy: không tìm thấy đúng một hồ sơ theo mã, hoặc hồ sơ đã có dòng mục lục, thì bỏ qua hồ sơ đó.
"""
import datetime
import importlib
import json
from pathlib import Path

from django.db import migrations

TEP = Path(__file__).resolve().parent.parent / "du_lieu" / "muc_luc_ktnq_2024_12122026.json"


def ap_dung(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    from apps.danh_muc.dich_vu import _khong_dau

    HoSo = apps.get_model("ho_so", "HoSo")
    VanBan = apps.get_model("ho_so", "VanBanHoSo")
    User = apps.get_model("tai_khoan", "NguoiDung")
    nguoi = User.objects.filter(username="luutrucoquan1").first()
    du_lieu = json.loads(TEP.read_text(encoding="utf-8"))
    da_ghi, bo_qua = {}, {}
    for ma, dong in du_lieu.items():
        ds = list(HoSo.objects.filter(ma__iexact=ma).exclude(trang_thai="HUY_NHAP"))
        if len(ds) != 1:
            bo_qua[ma] = f"tìm thấy {len(ds)} hồ sơ"
            continue
        hs = ds[0]
        if VanBan.objects.filter(ho_so_id=hs.pk).exists():
            bo_qua[ma] = "đã có mục lục"
            continue
        moi = []
        for o in dong:
            vb = VanBan(ho_so_id=hs.pk, stt=o["stt"], so_ky_hieu=o["so_ky_hieu"],
                        ngay=datetime.date.fromisoformat(o["ngay"]), trich_yeu=o["trich_yeu"], tac_gia=o["tac_gia"],
                        to_so=o["to_so"], ghi_chu=o["ghi_chu"], nguoi_ghi=nguoi)
            vb.tim_kiem = " ".join(_khong_dau(x) for x in (vb.so_ky_hieu, vb.trich_yeu, vb.tac_gia, vb.ghi_chu) if x)
            moi.append(vb)
        VanBan.objects.bulk_create(moi)
        da_ghi[ma] = len(moi)
    if not da_ghi and not bo_qua:
        return
    nk = importlib.import_module("apps.ho_so.migrations.0020_hon_ro_tang_1")
    nk._ghi_nhat_ky(apps, schema_editor, nguoi,
                    f"Ghi mục lục văn bản (M02) cho {len(da_ghi)} hồ sơ KTNQ 2024 theo ảnh chụp gửi 12/12/2026",
                    {"da_ghi": da_ghi, "bo_qua": bo_qua})


class Migration(migrations.Migration):
    dependencies = [("ho_so", "0021_hon_ro_tang_1_chay_lai")]
    operations = [migrations.RunPython(ap_dung, migrations.RunPython.noop)]
