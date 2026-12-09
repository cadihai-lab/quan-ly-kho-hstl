"""Cập nhật và bổ sung hồ sơ theo danh mục hai kho Vĩnh Hiệp, Hòn Rớ (tệp gửi ngày 09/12/2026).

Dữ liệu trong du_lieu/danh_muc_hai_kho_09122026.json, lập bằng cách đối chiếu hai tệp với CSDL lúc 09/12/2026:
- cap_nhat: hồ sơ đã có. Hồ sơ CT kế toán, nhà khách 2016-2024 trước ghi nhầm kho Vĩnh Hiệp (mã VH-...,
  chưa có vị trí) chuyển sang kho Hòn Rớ: đổi mã HR-KTNQ-CTKT-<năm>-<số TT trên nhãn>, gắn tầng kệ, đưa vào kho.
  Hồ sơ Vĩnh Hiệp: gắn hoặc sửa tầng kệ, sửa tiêu đề theo tệp, sửa mã CT kế toán 2015 theo số trên nhãn.
  Ba hồ sơ bị gộp vào hồ sơ khác (sổ ghi chung một số thứ tự) chuyển sang trạng thái "đã hủy nháp".
- them_moi: hồ sơ chưa có, nguồn "Nhập dữ liệu cũ", có tầng kệ thì đưa thẳng vào kho.
Tên khách hàng trong tiêu đề không đưa vào mã nguồn: thay bằng "[tên khách hàng]" và ghi điểm cần rà soát.

An toàn khi chạy: chỉ làm khi CSDL có đúng các hồ sơ này (CSDL mới, CSDL kiểm thử thì bỏ qua). Hồ sơ nào có mã khác
với lúc lập dữ liệu thì bỏ qua và ghi vào nhật ký, không dừng triển khai. Chạy lại không tạo trùng (mã đã có thì bỏ qua).
"""
import json
import re
from pathlib import Path

from django.db import migrations
from django.utils import timezone

TEP = Path(__file__).resolve().parent.parent / "du_lieu" / "danh_muc_hai_kho_09122026.json"
MAU_TG = re.compile(r"^(?:(\d{1,2})/)?(?:(\d{1,2})/)?(\d{4})$")


def _nam(tg):
    m = MAU_TG.match((tg or "").strip())
    return int(m.group(3)) if m else None


def _khong_dau(s):
    from apps.danh_muc.dich_vu import _khong_dau as kd

    return kd(s)


def _thoi_han(chu):
    m = re.fullmatch(r"\s*(\d+)\s*năm\s*", chu or "")
    if m:
        return "SO_NAM", int(m.group(1)), f"{int(m.group(1))} năm"
    return None


def _bo_ra_soat(rs, co_vi_tri, co_thoi_han):
    giu = []
    for dong in (rs or "").split("\n"):
        if not dong.strip():
            continue
        if co_vi_tri and dong.startswith(("Chưa có vị trí", "Chưa xác định được tầng kệ")):
            continue
        if co_thoi_han and dong.startswith(("Chưa có thời hạn", "Chưa gán thời hạn")):
            continue
        giu.append(dong)
    return "\n".join(giu)


def _ghi_nhat_ky(apps, schema_editor, nguoi, mo_ta, du_lieu):
    from apps.nhat_ky.dich_vu import (
        HASH_GOC,
        KHOA_TU_VAN_NHAT_KY,
        _lam_sach_json,
        tinh_hash,
    )

    NhatKy = apps.get_model("nhat_ky", "NhatKyHeThong")
    with schema_editor.connection.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(%s)", [KHOA_TU_VAN_NHAT_KY])
    truoc = NhatKy.objects.order_by("-id").values_list("hash", flat=True).first() or HASH_GOC
    d = {
        "thoi_gian": timezone.now(), "nguoi_dung_id": nguoi.pk if nguoi else None,
        "ten_dang_nhap": nguoi.username if nguoi else "", "dia_chi_ip": None, "hanh_dong": "NHAP_DU_LIEU",
        "doi_tuong": "ho_so.HoSo", "doi_tuong_id": "", "mo_ta": mo_ta,
        "du_lieu_truoc": None, "du_lieu_sau": _lam_sach_json(du_lieu),
    }
    d["hash_truoc"] = truoc
    d["hash"] = tinh_hash(d, truoc)
    NhatKy.objects.create(**d)


def ap_dung(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    HoSo = apps.get_model("ho_so", "HoSo")
    Phong = apps.get_model("ho_so", "Phong")
    ViTri = apps.get_model("kho", "ViTri")
    DonVi = apps.get_model("to_chuc", "DonVi")
    User = apps.get_model("tai_khoan", "NguoiDung")
    du_lieu = json.loads(TEP.read_text(encoding="utf-8"))
    cap_nhat, them_moi = du_lieu["cap_nhat"], du_lieu["them_moi"]
    # Chỉ chạy trên CSDL có đúng các hồ sơ đã đối chiếu.
    mau = cap_nhat[:20]
    khop = sum(HoSo.objects.filter(pk=u["id"], ma=u["ma_cu"]).exists() for u in mau)
    if khop < len(mau) // 2:
        return
    don_vi = {d.ma: d for d in DonVi.objects.filter(ma__in=["KTNQ", "PGDNNT"])}
    vi_tri = {v.ma: v for v in ViTri.objects.filter(loai="NGAN", con_su_dung=True)}
    goc = DonVi.objects.filter(ma="4700").first()
    phong = Phong.objects.filter(don_vi_id=goc.pk).first() if goc else None
    if phong is None and Phong.objects.count() == 1:
        phong = Phong.objects.first()
    nguoi = User.objects.filter(username="luutrucoquan1").first()

    bo_qua, dem = [], {"cap_nhat": 0, "doi_ma": 0, "gan_vi_tri": 0, "gop": 0, "them_moi": 0}
    for u in cap_nhat:
        h = HoSo.objects.filter(pk=u["id"]).first()
        if h is None or h.ma != u["ma_cu"] or h.hop_id:
            bo_qua.append(u["ma_cu"])
            continue
        if "huy" in u:
            if h.trang_thai not in ("DA_NOP_LUU", "TRONG_KHO"):
                bo_qua.append(u["ma_cu"])
                continue
            h.trang_thai = "HUY_NHAP"
            h.vi_tri = None
            h.ghi_chu = (h.ghi_chu + "\n" if h.ghi_chu else "") + u["huy"]
            dem["gop"] += 1
        else:
            if u.get("ma") and u["ma"] != h.ma:
                h.ma = u["ma"]
                dem["doi_ma"] += 1
            if u.get("tieu_de"):
                h.tieu_de = u["tieu_de"]
            if u.get("bd"):
                h.thoi_gian_bat_dau = u["bd"]
            if u.get("kt"):
                h.thoi_gian_ket_thuc = u["kt"]
                h.nam_ket_thuc = _nam(u["kt"])
            if "ghi_chu" in u:
                h.ghi_chu = u["ghi_chu"].strip()
            th = _thoi_han(u.get("thoi_han"))
            if th:
                h.thoi_han_loai, h.thoi_han_so_nam, h.thoi_han_hien_thi = th
            vt = vi_tri.get(u.get("vi_tri") or "")
            if vt is not None:
                h.vi_tri = vt
                h.so_cu_vi_tri = f"Giá: {vt.ma}"
                if h.trang_thai == "DA_NOP_LUU":
                    h.trang_thai = "TRONG_KHO"
                dem["gan_vi_tri"] += 1
            h.can_ra_soat = _bo_ra_soat(h.can_ra_soat, h.vi_tri_id is not None, h.thoi_han_loai == "SO_NAM")
        h.tim_kiem = " ".join(_khong_dau(x) for x in (h.ma, h.tieu_de, h.ghi_chu) if x)
        h.save()
        dem["cap_nhat"] += 1

    da_co = {(d, m.upper()) for d, m in HoSo.objects.exclude(trang_thai="HUY_NHAP").values_list("don_vi_id", "ma")}
    for o in them_moi:
        dv = don_vi.get(o["don_vi"])
        if dv is None or (dv.pk, o["ma"].upper()) in da_co:
            bo_qua.append(o["ma"])
            continue
        vt = vi_tri.get(o["vi_tri"] or "")
        th = _thoi_han(o["thoi_han"]) or ("KHAC", None, "")
        rs = o["can_ra_soat"]
        if o["vi_tri"] and vt is None:
            rs = (rs + "\n" if rs else "") + f"Chưa có tầng kệ {o['vi_tri']} trong sơ đồ kho."
        h = HoSo(don_vi=dv, ma=o["ma"], tieu_de=o["tieu_de"], thoi_gian_bat_dau=o["bd"],
                 thoi_gian_ket_thuc=o["kt"], nam_ket_thuc=_nam(o["kt"]), ghi_chu=o["ghi_chu"],
                 thoi_han_loai=th[0], thoi_han_so_nam=th[1], thoi_han_hien_thi=th[2], phong=phong,
                 trang_thai="TRONG_KHO" if vt else "DA_NOP_LUU", nguon="DU_LIEU_CU", hinh_thuc="GIAY",
                 vi_tri=vt, so_cu_vi_tri=f"Giá: {vt.ma}" if vt else "", so_cu_nguon=o["nguon"][:300],
                 can_ra_soat=rs, nguoi_tao=nguoi)
        h.tim_kiem = " ".join(_khong_dau(x) for x in (h.ma, h.tieu_de, h.ghi_chu) if x)
        h.save()
        da_co.add((dv.pk, o["ma"].upper()))
        dem["them_moi"] += 1

    _ghi_nhat_ky(apps, schema_editor, nguoi,
                 "Cập nhật, bổ sung hồ sơ theo danh mục kho Vĩnh Hiệp và kho Hòn Rớ gửi 09/12/2026 "
                 "(chuyển hồ sơ 2016-2024 sang kho Hòn Rớ, gắn tầng kệ, thêm hồ sơ mới)",
                 {**dem, "bo_qua": bo_qua[:200], "so_bo_qua": len(bo_qua),
                  "tep": ["DANH_MUC_HO_SO_KHO_VINH_HIEP.xlsx", "DANH_MUC_HO_SO_KHO_HON_RO.xlsx"]})


class Migration(migrations.Migration):
    dependencies = [
        ("ho_so", "0013_gan_phong_du_lieu_cu"),
        ("kho", "0008_hon_ro_day_11_tra_lai"),
        ("nhat_ky", "0006_alter_nhatkyhethong_hanh_dong"),
        ("tai_khoan", "0013_tai_khoan_co_cau_moi"),
        ("to_chuc", "0002_co_cau_agribank_khanh_hoa"),
    ]
    operations = [migrations.RunPython(ap_dung, migrations.RunPython.noop)]
