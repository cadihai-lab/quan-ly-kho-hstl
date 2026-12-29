"""Đọc tệp dữ liệu kho, nhận thao tác từ điện thoại, tính kết quả.

Kết quả luôn tính lại từ chuỗi thao tác: cùng một đối tượng thì thao tác có (giờ, mã) lớn nhất thắng.
static/kk/gop.js dùng đúng quy tắc này trên điện thoại; sửa một bên thì phải sửa bên kia.
"""
import secrets
import time
import uuid
from datetime import datetime, timezone
from functools import lru_cache

from django.conf import settings
from django.db import transaction
from django.utils.dateparse import parse_datetime

from .models import Dot, SuKien

BANG_CHU = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # bỏ I, L, O, 0, 1 cho khỏi đọc nhầm
KET_QUA_HO_SO = ("CO", "THIEU", "HU_HONG", "")  # "" là bỏ chọn


class TepSai(ValueError):
    pass


def _la(gia_tri, kieu, toi_da=2000):
    if kieu is int:
        return isinstance(gia_tri, int) and not isinstance(gia_tri, bool) and 0 <= gia_tri < 2**63
    if kieu is str:
        # PostgreSQL không lưu được ký tự NUL và nửa cặp surrogate
        return (isinstance(gia_tri, str) and len(gia_tri) <= toi_da
                and not any(c == "\x00" or "\ud800" <= c <= "\udfff" for c in gia_tri))
    return isinstance(gia_tri, kieu)


def _khop(d, mau):
    return isinstance(d, dict) and all(
        k in d and any(d[k] is None if kieu is None else _la(d[k], kieu, 20000) for kieu in cac_kieu)
        for k, cac_kieu in mau.items())


MAU_KHO = {"ma": (str,), "ten": (str,), "lay_luc": (str,)}
MAU_HOP = {"id": (int,), "ma": (str,), "vi_tri": (str,), "de_roi": (bool,), "ho_so": (list,)}
MAU_HO_SO = {"id": (int,), "ma": (str,), "tieu_de": (str,), "so": (int, None), "don_vi": (str,), "thoi_gian": (str,),
             "thoi_han": (str,), "so_to": (int, None), "dang_muon": (bool,)}


def kiem_tra_goi(d):
    """Trả về gói chỉ gồm các khóa đã biết; sai chỗ nào cũng TepSai."""
    if not isinstance(d, dict) or d.get("dinh_dang") != "kiem-ke/du-lieu-kho" or d.get("phien_ban") != 1:
        raise TepSai
    hop = d.get("hop")
    if not _khop(d.get("kho"), MAU_KHO) or not isinstance(hop, list) or not hop:
        raise TepSai
    try:
        if parse_datetime(d["kho"]["lay_luc"]).tzinfo is None:
            raise TepSai
    except (ValueError, AttributeError):
        raise TepSai from None
    if not all(_khop(h, MAU_HOP) and all(_khop(x, MAU_HO_SO) for x in h["ho_so"]) for h in hop):
        raise TepSai
    ids_hop, ids_hs = [h["id"] for h in hop], [x["id"] for h in hop for x in h["ho_so"]]
    if len(set(ids_hop)) != len(ids_hop) or len(set(ids_hs)) != len(ids_hs):
        raise TepSai
    return {"dinh_dang": d["dinh_dang"], "phien_ban": 1, "kho": {k: d["kho"][k] for k in MAU_KHO},
            "hop": [{**{k: h[k] for k in MAU_HOP}, "ho_so": [{k: x[k] for k in MAU_HO_SO} for x in h["ho_so"]]}
                    for h in hop]}


def tao_dot(d, ten):
    d = kiem_tra_goi(d)
    return Dot.objects.create(ma="".join(secrets.choice(BANG_CHU) for _ in range(10)), ten=ten[:255], goi=d)


@lru_cache(maxsize=16)
def _ids(dot_id):
    """Gói không đổi sau khi tạo và số đợt không dùng lại, nên nhớ được; khỏi đọc cả gói ở mỗi lượt đồng bộ."""
    hop = Dot.objects.values_list("goi", flat=True).get(pk=dot_id)["hop"]
    return {h["id"] for h in hop}, {x["id"] for h in hop for x in h["ho_so"]}


def _so(khoa):
    return int(khoa) if khoa.isascii() and khoa.isdigit() and len(khoa) < 19 and str(int(khoa)) == khoa else None


def _hop_le(e, ids_hop, ids_hs):
    khoa, d = e.get("khoa"), e.get("d")
    if not (_la(khoa, str, 36) and isinstance(d, dict) and _la(e.get("luc"), int)):
        return None
    loai = e.get("loai")
    if loai == "HS":
        if (_so(khoa) in ids_hs and d.get("kq") in KET_QUA_HO_SO and _la(d.get("ghi_chu"), str, 500)
                and (d["kq"] != "HU_HONG" or d["ghi_chu"].strip())):
            return {"kq": d["kq"], "ghi_chu": d["ghi_chu"].strip()}
    elif loai == "HOP":
        if (_so(khoa) in ids_hop and isinstance(d.get("xong"), bool) and isinstance(d.get("khong_tim_thay"), bool)
                and _la(d.get("sai_vi_tri"), str, 255) and _la(d.get("tinh_trang"), str, 500)):
            return {k: d[k] for k in ("xong", "khong_tim_thay", "sai_vi_tri", "tinh_trang")}
    elif loai in ("THUA", "XOA_THUA"):
        try:
            if str(uuid.UUID(khoa)) != khoa:
                return None
        except ValueError:
            return None
        if loai == "XOA_THUA":
            return {}
        if (_la(d.get("hop"), int) and d["hop"] in ids_hop and _la(d.get("ma"), str, 60)
                and _la(d.get("mo_ta"), str, 400) and _la(d.get("ghi_chu"), str, 500)
                and (d["ma"].strip() or d["mo_ta"].strip())):
            return {"hop": d["hop"], **{k: d[k].strip() for k in ("ma", "mo_ta", "ghi_chu")}}
    return None


def ghi_su_kien(dot_id, nguoi, ds):
    """Ghi các thao tác hợp lệ chưa có, trả về mã các thao tác bị từ chối.

    Khóa dòng đợt để số thứ tự tăng đúng theo lúc ghi xong: máy hỏi "có gì mới từ N" không bao giờ nhảy qua số nào.
    """
    ids = _ids(dot_id)
    bay_gio = int(time.time() * 1000)
    moi, tu_choi = {}, []
    for e in ds:
        d = _hop_le(e, *ids)
        if d is None or not isinstance(e["loai"], str):
            tu_choi.append(e["id"])
        else:
            moi.setdefault(e["id"], (e, d))
    if moi:
        with transaction.atomic():
            dot = Dot.objects.select_for_update().defer("goi").get(pk=dot_id)
            da_co = {str(m) for m in SuKien.objects.filter(dot_id=dot_id, ma__in=list(moi)).values_list("ma", flat=True)}
            them = []
            for ma, (e, d) in moi.items():
                if ma not in da_co:
                    dot.seq += 1
                    them.append(SuKien(dot_id=dot_id, seq=dot.seq, ma=ma, loai=e["loai"], khoa=e["khoa"], d=d,
                                       nguoi=nguoi, luc=min(e["luc"], bay_gio)))
            SuKien.objects.bulk_create(them)
            dot.save(update_fields=["seq"])
    return tu_choi


def su_kien_moi(dot_id, tu):
    """(danh sách thao tác có seq > tu, còn nữa không)"""
    n = settings.SU_KIEN_MOI_TRANG
    ds = [{"seq": s.seq, "id": str(s.ma), "luc": s.luc, "loai": s.loai, "khoa": s.khoa, "d": s.d, "nguoi": s.nguoi}
          for s in SuKien.objects.filter(dot_id=dot_id, seq__gt=tu).order_by("seq")[:n + 1]]
    return ds[:n], len(ds) > n


def gop(ds):
    """Thao tác thắng của từng đối tượng: {(nhóm, khóa): thao tác}."""
    kq = {}
    for e in ds:
        k = ("THUA" if e["loai"] == "XOA_THUA" else e["loai"], e["khoa"])
        if k not in kq or (e["luc"], e["id"]) > (kq[k]["luc"], kq[k]["id"]):
            kq[k] = e
    return kq


def _luc(e):
    return datetime.fromtimestamp(e["luc"] / 1000, timezone.utc)


def ket_qua(dot, den=None):
    """Kết quả từng hộp/tầng theo thứ tự trong gói; kq = "" là chưa kiểm."""
    ds = SuKien.objects.filter(dot=dot)
    if den is not None:
        ds = ds.filter(seq__lte=den)
    kq = gop({"id": str(s.ma), "luc": s.luc, "loai": s.loai, "khoa": s.khoa, "d": s.d, "nguoi": s.nguoi} for s in ds)
    thua = {}
    for e in sorted(kq.values(), key=lambda x: (x["luc"], x["id"])):
        if e["loai"] == "THUA":
            thua.setdefault(e["d"]["hop"], []).append({**e["d"], "nguoi": e["nguoi"], "luc": _luc(e)})
    cac_hop = []
    for h in dot.goi["hop"]:
        e = kq.get(("HOP", str(h["id"])))
        d = e["d"] if e else {"xong": False, "khong_tim_thay": False, "sai_vi_tri": "", "tinh_trang": ""}
        khong_thay = d["xong"] and d["khong_tim_thay"]
        ho_so = []
        for x in h["ho_so"]:
            s = kq.get(("HS", str(x["id"])))
            if khong_thay:
                ho_so.append({"hs": x, "kq": "THIEU", "ghi_chu": "Không tìm thấy cả hộp/tầng", "nguoi": e["nguoi"],
                              "luc": _luc(e)})
            else:
                ho_so.append({"hs": x, "kq": s["d"]["kq"] if s else "", "ghi_chu": s["d"]["ghi_chu"] if s else "",
                              "nguoi": s["nguoi"] if s else "", "luc": _luc(s) if s else None})
        cac_hop.append({**d, "hop": h, "xong": d["xong"] and all(x["kq"] for x in ho_so), "ho_so": ho_so,
                        "nguoi": e["nguoi"] if e else "", "luc": _luc(e) if e else None, "thua": thua.get(h["id"], [])})
    return cac_hop
