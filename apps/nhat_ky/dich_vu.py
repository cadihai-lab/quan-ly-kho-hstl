"""Ghi và kiểm tra nhật ký hệ thống có chuỗi băm."""
import hashlib
import json
from datetime import timezone as dt_timezone

from django.db import connection, transaction
from django.utils import timezone

from .models import NhatKyHeThong

HASH_GOC = "0" * 64
# Khóa tư vấn PostgreSQL để các lần ghi nhật ký nối chuỗi tuần tự, không tranh chấp.
KHOA_TU_VAN_NHAT_KY = 734_201_001


def _chuan_hoa(gia_tri):
    return json.dumps(gia_tri, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def tinh_hash(ban_ghi_dict, hash_truoc):
    """Băm SHA-256 trên nội dung chuẩn hóa của một dòng nhật ký cộng hash dòng trước."""
    noi_dung = {
        "thoi_gian": ban_ghi_dict["thoi_gian"].astimezone(dt_timezone.utc).isoformat(),
        "nguoi_dung_id": ban_ghi_dict.get("nguoi_dung_id"),
        "ten_dang_nhap": ban_ghi_dict.get("ten_dang_nhap") or "",
        "dia_chi_ip": ban_ghi_dict.get("dia_chi_ip"),
        "hanh_dong": ban_ghi_dict["hanh_dong"],
        "doi_tuong": ban_ghi_dict.get("doi_tuong") or "",
        "doi_tuong_id": str(ban_ghi_dict.get("doi_tuong_id") or ""),
        "mo_ta": ban_ghi_dict.get("mo_ta") or "",
        "du_lieu_truoc": ban_ghi_dict.get("du_lieu_truoc"),
        "du_lieu_sau": ban_ghi_dict.get("du_lieu_sau"),
        "hash_truoc": hash_truoc,
    }
    return hashlib.sha256(_chuan_hoa(noi_dung).encode("utf-8")).hexdigest()


def _lam_sach_json(du_lieu):
    """Đưa dữ liệu về dạng JSON thuần để hash khi ghi và khi đọc lại trùng nhau."""
    if du_lieu is None:
        return None
    return json.loads(_chuan_hoa(du_lieu))


def ghi(hanh_dong, *, nguoi_dung=None, ten_dang_nhap="", dia_chi_ip=None, doi_tuong="", doi_tuong_id="",
        mo_ta="", du_lieu_truoc=None, du_lieu_sau=None):
    """Ghi một dòng nhật ký. Luôn chạy trong giao dịch riêng của nó (savepoint)."""
    if nguoi_dung is not None and not getattr(nguoi_dung, "is_authenticated", False):
        nguoi_dung = None
    if nguoi_dung is not None and not ten_dang_nhap:
        ten_dang_nhap = nguoi_dung.get_username()
    du_lieu = {
        "thoi_gian": timezone.now(),
        "nguoi_dung_id": nguoi_dung.pk if nguoi_dung is not None else None,
        "ten_dang_nhap": ten_dang_nhap[:150],
        "dia_chi_ip": dia_chi_ip,
        "hanh_dong": hanh_dong,
        "doi_tuong": doi_tuong[:100],
        "doi_tuong_id": str(doi_tuong_id)[:64],
        "mo_ta": mo_ta,
        "du_lieu_truoc": _lam_sach_json(du_lieu_truoc),
        "du_lieu_sau": _lam_sach_json(du_lieu_sau),
    }
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(%s)", [KHOA_TU_VAN_NHAT_KY])
        hash_truoc = NhatKyHeThong.objects.order_by("-id").values_list("hash", flat=True).first() or HASH_GOC
        du_lieu["hash_truoc"] = hash_truoc
        du_lieu["hash"] = tinh_hash(du_lieu, hash_truoc)
        return NhatKyHeThong.objects.create(**du_lieu)


def kiem_tra_chuoi():
    """Duyệt toàn bộ nhật ký theo thứ tự ghi; trả về (hợp_lệ, số_dòng, danh_sách_lỗi)."""
    loi = []
    hash_truoc = HASH_GOC
    so_dong = 0
    for dong in NhatKyHeThong.objects.order_by("id").values().iterator(chunk_size=2000):
        so_dong += 1
        if dong["hash_truoc"] != hash_truoc:
            loi.append(f"Dòng {dong['id']}: không nối đúng với dòng trước (có dòng bị xóa hoặc chèn).")
        tinh_lai = tinh_hash(dong, dong["hash_truoc"])
        if tinh_lai != dong["hash"]:
            loi.append(f"Dòng {dong['id']}: nội dung không khớp mã băm (đã bị sửa).")
        hash_truoc = dong["hash"]
    return (not loi, so_dong, loi)
