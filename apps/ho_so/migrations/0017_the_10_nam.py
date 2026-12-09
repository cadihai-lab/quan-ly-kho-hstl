"""Hồ sơ phát hành thẻ (mục 1113 QĐ 1876): 5 năm → 10 năm tính từ năm phát hành.

Mục 1113 ghi "5 năm, kể từ năm chấm dứt sử dụng thẻ", nhưng năm kết thúc của các hồ sơ sổ cũ là năm phát hành thẻ.
Anh Long xác định 09/12/2026: hồ sơ thẻ đưa vào kho đa phần thẻ chưa chấm dứt, thẻ còn dùng thêm 5 năm, nên lưu
5 + 5 = 10 năm tính từ năm kết thúc hồ sơ. Biết năm chấm dứt thật thì cán bộ lưu trữ sửa từng hồ sơ. Chỉ sửa hồ sơ đang 5 năm theo mục 1113 (do lô 0015 gán), còn sửa được (chưa hủy, không nằm trong đợt xét hủy
chưa xong). Mỗi hồ sơ một dòng nhật ký SUA, cộng một dòng tổng hợp. CSDL không có các hồ sơ này thì không làm gì.
"""
from django.db import migrations
from django.utils import timezone

CAN_CU_CU = "Mục 1113 QĐ 1876/QĐ-NHNo.KH-TH"
CAN_CU = ("Mục 1113 QĐ 1876/QĐ-NHNo.KH-TH (Hồ sơ khách hàng phát hành thẻ: 5 năm kể từ năm chấm dứt sử dụng thẻ); "
          "hồ sơ kết thúc năm {nam}, thẻ còn sử dụng thêm 5 năm (chưa rõ năm chấm dứt, xác định 09/12/2026) "
          "nên lưu 10 năm")
DOT_DANG_MO = ["LAP_DANH_MUC", "HOI_DONG", "DA_HOP", "DA_QUYET_DINH", "DA_BAN_GIAO"]


def ap_dung(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    from apps.nhat_ky.dich_vu import (
        HASH_GOC,
        KHOA_TU_VAN_NHAT_KY,
        _lam_sach_json,
        tinh_hash,
    )

    HoSo = apps.get_model("ho_so", "HoSo")
    DongDanhMuc = apps.get_model("xet_huy", "DongDanhMuc")
    NhatKy = apps.get_model("nhat_ky", "NhatKyHeThong")
    User = apps.get_model("tai_khoan", "NguoiDung")
    dang_xet = DongDanhMuc.objects.filter(con_trong_danh_muc=True, dot__trang_thai__in=DOT_DANG_MO).values("ho_so_id")
    ds = list(HoSo.objects.filter(thoi_han_loai="SO_NAM", thoi_han_so_nam=5, thoi_han_can_cu__startswith=CAN_CU_CU,
                                  trang_thai__in=["CHO_TIEP_NHAN", "DA_NOP_LUU", "TRONG_KHO"])
              .exclude(pk__in=dang_xet).order_by("pk"))
    if not ds:
        return
    nguoi = User.objects.filter(username="luutrucoquan1").first()
    with schema_editor.connection.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(%s)", [KHOA_TU_VAN_NHAT_KY])
    hash_truoc = [NhatKy.objects.order_by("-id").values_list("hash", flat=True).first() or HASH_GOC]

    def ghi(mo_ta, doi_tuong_id="", truoc=None, sau=None, hanh_dong="SUA"):
        d = {"thoi_gian": timezone.now(), "nguoi_dung_id": nguoi.pk if nguoi else None,
             "ten_dang_nhap": nguoi.username if nguoi else "", "dia_chi_ip": None, "hanh_dong": hanh_dong,
             "doi_tuong": "ho_so.HoSo", "doi_tuong_id": str(doi_tuong_id), "mo_ta": mo_ta,
             "du_lieu_truoc": _lam_sach_json(truoc), "du_lieu_sau": _lam_sach_json(sau)}
        d["hash_truoc"] = hash_truoc[0]
        d["hash"] = tinh_hash(d, hash_truoc[0])
        NhatKy.objects.create(**d)
        hash_truoc[0] = d["hash"]

    for h in ds:
        truoc = {"thoi_han": h.thoi_han_hien_thi, "loai_ho_so": "", "can_cu": h.thoi_han_can_cu,
                 "can_ra_soat": h.can_ra_soat}
        can_cu = CAN_CU.format(nam=h.nam_ket_thuc or "?")
        h.thoi_han_so_nam, h.thoi_han_hien_thi, h.thoi_han_can_cu = 10, "10 năm", can_cu[:300]
        h.save(update_fields=["thoi_han_so_nam", "thoi_han_hien_thi", "thoi_han_can_cu", "ngay_cap_nhat"])
        sau = dict(truoc, thoi_han="10 năm", can_cu=h.thoi_han_can_cu)
        ghi(f"Sửa thời hạn hồ sơ {h.ma}: 5 năm → 10 năm. Căn cứ: {h.thoi_han_can_cu}", h.pk, truoc, sau)
    ghi("Hồ sơ phát hành thẻ (mục 1113): 5 năm → 10 năm tính từ năm phát hành (xác định 09/12/2026)", "", None,
        {"so_ho_so": len(ds)}, hanh_dong="NHAP_DU_LIEU")


class Migration(migrations.Migration):
    dependencies = [("ho_so", "0016_chot_dot_nhap_kho_1"), ("xet_huy", "0003_dot_xet_huy_chi_nhanh")]
    operations = [migrations.RunPython(ap_dung, migrations.RunPython.noop)]
