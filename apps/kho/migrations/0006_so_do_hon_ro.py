"""Nạp sơ đồ mặt bằng kho Hòn Rớ (3 tầng) theo hình người dùng gửi 08/12/2026.

An toàn: chỉ nạp khi kho mã HR tồn tại, chưa có sơ đồ, và mọi kệ trong sơ đồ đã có trong kho (cùng kho). Nếu thiếu thì
không làm gì và in danh sách mã thiếu ra nhật ký deploy. Không tạo, không xóa vị trí nào."""
import json
from pathlib import Path

from django.db import migrations


def nap(apps, schema_editor):
    ViTri = apps.get_model("kho", "ViTri")
    kho = ViTri.objects.filter(ma="HR", loai="KHO").first()
    if kho is None:
        print("\n  [so_do_hon_ro] Không có kho mã HR: bỏ qua.")
        return
    if kho.so_do:
        print("\n  [so_do_hon_ro] Kho HR đã có sơ đồ: giữ nguyên.")
        return
    du_lieu = json.loads((Path(__file__).resolve().parent.parent / "du_lieu" / "so_do_hon_ro.json")
                         .read_text(encoding="utf-8"))
    co = set(ViTri.objects.filter(kho_id=kho.pk).values_list("ma", flat=True))
    thieu = sorted(o["ma"] for o in du_lieu["o"] if o["ma"].upper() not in {c.upper() for c in co})
    if thieu:
        print(f"\n  [so_do_hon_ro] Chưa nạp: kho HR thiếu {len(thieu)} kệ trong sơ đồ: {', '.join(thieu)}")
        return
    kho.so_do = du_lieu
    kho.save(update_fields=["so_do"])
    print(f"\n  [so_do_hon_ro] Đã nạp sơ đồ kho HR: {len(du_lieu['o'])} ô kệ.")


class Migration(migrations.Migration):
    dependencies = [("kho", "0005_so_m09_m11")]
    operations = [migrations.RunPython(nap, migrations.RunPython.noop)]
