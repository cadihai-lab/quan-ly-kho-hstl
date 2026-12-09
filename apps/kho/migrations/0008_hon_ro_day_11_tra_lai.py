"""Kho Hòn Rớ, dãy 11: người dùng xác nhận lại 09/12/2026 cách xếp ban đầu là đúng
(K05 bên trái, K01 bên phải). Đưa vị trí vẽ về như cũ; giữ nguyên việc K01, K05 chỉ có 5 tầng (0007)."""
from django.db import migrations

X_DUNG = {"HR-D11-K01": 780, "HR-D11-K02": 660, "HR-D11-K03": 540, "HR-D11-K04": 420, "HR-D11-K05": 300}
X_0007 = {"HR-D11-K01": 300, "HR-D11-K02": 420, "HR-D11-K03": 540, "HR-D11-K04": 660, "HR-D11-K05": 780}


def tra_lai(apps, schema_editor):
    ViTri = apps.get_model("kho", "ViTri")
    kho = ViTri.objects.filter(ma="HR", loai="KHO").first()
    if kho is None or not kho.so_do:
        return
    so_do = kho.so_do
    o_d11 = {o["ma"]: o for o in so_do.get("o", []) if o.get("ma") in X_DUNG}
    hien_tai = {ma: o.get("x") for ma, o in o_d11.items()}
    if hien_tai == X_0007:
        for ma, o in o_d11.items():
            o["x"] = X_DUNG[ma]
        kho.so_do = so_do
        kho.save(update_fields=["so_do"])
        print("\n  [hon_ro_day_11_tra_lai] Dãy 11: đưa về K05 bên trái, K01 bên phải.")
    elif hien_tai != X_DUNG:
        print(f"\n  [hon_ro_day_11_tra_lai] Sơ đồ dãy 11 khác bố trí dự kiến, không sửa: {hien_tai}")


class Migration(migrations.Migration):
    dependencies = [("kho", "0007_hon_ro_day_11")]
    operations = [migrations.RunPython(tra_lai, migrations.RunPython.noop)]
