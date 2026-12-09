"""Kho Hòn Rớ, dãy 11 (người dùng xác nhận 09/12/2026):
- Kệ K01 tính từ trái sang phải: đảo vị trí vẽ K01..K05 trên sơ đồ đã nạp.
- Kệ K01 và K05 chỉ có 5 tầng: tầng T06 của hai kệ này chuyển sang "ngừng sử dụng".

An toàn: không xóa vị trí nào (CSDL chặn xóa vị trí). Chỉ đổi tọa độ ô khi sơ đồ còn đúng bố trí cũ.
Tầng T06 nào còn hộp hoặc hồ sơ thì giữ nguyên và in ra nhật ký deploy."""
from django.db import migrations

X_MOI = {"HR-D11-K01": 300, "HR-D11-K02": 420, "HR-D11-K03": 540, "HR-D11-K04": 660, "HR-D11-K05": 780}
X_CU = {"HR-D11-K01": 780, "HR-D11-K02": 660, "HR-D11-K03": 540, "HR-D11-K04": 420, "HR-D11-K05": 300}
TANG_THUA = ["HR-D11-K01-T06", "HR-D11-K05-T06"]


def cap_nhat(apps, schema_editor):
    ViTri = apps.get_model("kho", "ViTri")
    Hop = apps.get_model("kho", "Hop")
    HoSo = apps.get_model("ho_so", "HoSo")
    kho = ViTri.objects.filter(ma="HR", loai="KHO").first()
    if kho is None:
        print("\n  [hon_ro_day_11] Không có kho mã HR: bỏ qua.")
        return
    so_do = kho.so_do
    if so_do:
        o_d11 = {o["ma"]: o for o in so_do.get("o", []) if o.get("ma") in X_MOI}
        hien_tai = {ma: o.get("x") for ma, o in o_d11.items()}
        if hien_tai == X_CU:
            for ma, o in o_d11.items():
                o["x"] = X_MOI[ma]
            kho.so_do = so_do
            kho.save(update_fields=["so_do"])
            print("\n  [hon_ro_day_11] Đã đảo thứ tự kệ dãy 11 trên sơ đồ (K01 bên trái).")
        elif hien_tai == X_MOI:
            print("\n  [hon_ro_day_11] Sơ đồ dãy 11 đã đúng thứ tự: giữ nguyên.")
        else:
            print(f"\n  [hon_ro_day_11] Sơ đồ dãy 11 khác bố trí dự kiến, không sửa: {hien_tai}")
    for ma in TANG_THUA:
        t = ViTri.objects.filter(ma=ma, kho_id=kho.pk).first()
        if t is None or not t.con_su_dung:
            continue
        if (ViTri.objects.filter(vi_tri_cha_id=t.pk).exists() or Hop.objects.filter(vi_tri_id=t.pk).exists()
                or HoSo.objects.filter(vi_tri_id=t.pk).exists()):
            print(f"\n  [hon_ro_day_11] {ma} còn hộp/hồ sơ/vị trí con: giữ nguyên, cần chuyển đi trước.")
            continue
        t.con_su_dung = False
        t.ghi_chu = ((t.ghi_chu + " ") if t.ghi_chu else "") + "Kệ thực tế chỉ có 5 tầng (xác nhận 09/12/2026)."
        t.save(update_fields=["con_su_dung", "ghi_chu", "ngay_cap_nhat"])
        print(f"\n  [hon_ro_day_11] {ma}: ngừng sử dụng.")


class Migration(migrations.Migration):
    dependencies = [("kho", "0006_so_do_hon_ro"), ("ho_so", "0013_gan_phong_du_lieu_cu")]
    operations = [migrations.RunPython(cap_nhat, migrations.RunPython.noop)]
