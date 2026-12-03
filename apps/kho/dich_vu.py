from django.core.exceptions import ValidationError
from django.db import transaction

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip, yeu_cau_hien_tai
from apps.nhat_ky.models import NhatKyHeThong

from .models import DiChuyenHop, Hop, ViTri

KHOA_SUC_CHUA = 734_201_002


def kiem_tra_suc_chua(vi_tri, them=1):
    """Báo lỗi nếu đặt thêm `them` hộp vào vi_tri làm vượt sức chứa ở vị trí đó hoặc cấp trên."""
    for nut in [vi_tri, *vi_tri.ds_to_tien()]:
        if nut.suc_chua_hop is not None:
            dang_co = nut.so_hop()
            if dang_co + them > nut.suc_chua_hop:
                raise ValidationError(f"{nut} đã đủ sức chứa ({dang_co}/{nut.suc_chua_hop} hộp).")


def _khoa():
    from django.db import connection

    with connection.cursor() as c:
        c.execute("SELECT pg_advisory_xact_lock(%s)", [KHOA_SUC_CHUA])


@transaction.atomic
def tao_hop(hop, nguoi_dung):
    _khoa()
    if not hop.vi_tri.con_su_dung:
        raise ValidationError("Vị trí đã ngừng sử dụng.")
    kiem_tra_suc_chua(hop.vi_tri)
    hop.nguoi_tao = nguoi_dung
    hop.save()
    DiChuyenHop.objects.create(hop=hop, tu_vi_tri=None, den_vi_tri=hop.vi_tri, ly_do="Đặt hộp lần đầu",
                               nguoi_thuc_hien=nguoi_dung)
    return hop


@transaction.atomic
def di_chuyen_hop(hop, den, ly_do, nguoi_dung):
    _khoa()
    hop = Hop.objects.select_for_update().get(pk=hop.pk)
    if den.pk == hop.vi_tri_id:
        raise ValidationError("Hộp đang ở vị trí này.")
    if not den.con_su_dung:
        raise ValidationError("Vị trí đến đã ngừng sử dụng.")
    if not (ly_do or "").strip():
        raise ValidationError("Phải ghi lý do di chuyển.")
    if hop.con_su_dung:
        # Hộp đang ở trong cây của `den` (ví dụ chuyển từ Ngăn lên Kệ cha) không làm tăng số hộp của tổ tiên chung.
        cung_nhanh = {v.pk for v in [den, *den.ds_to_tien()]} & {v.pk for v in [hop.vi_tri, *hop.vi_tri.ds_to_tien()]}
        for nut in [den, *den.ds_to_tien()]:
            if nut.pk in cung_nhanh or nut.suc_chua_hop is None:
                continue
            if nut.so_hop() + 1 > nut.suc_chua_hop:
                raise ValidationError(f"{nut} đã đủ sức chứa ({nut.so_hop()}/{nut.suc_chua_hop} hộp).")
    tu = hop.vi_tri
    DiChuyenHop.objects.create(hop=hop, tu_vi_tri=tu, den_vi_tri=den, ly_do=ly_do.strip(), nguoi_thuc_hien=nguoi_dung)
    Hop.objects.filter(pk=hop.pk).update(vi_tri=den)
    nhat_ky.ghi(NhatKyHeThong.HanhDong.DI_CHUYEN, nguoi_dung=nguoi_dung, dia_chi_ip=lay_ip(yeu_cau_hien_tai()),
                doi_tuong="kho.Hop", doi_tuong_id=hop.pk, mo_ta=f"{hop}: {tu.ma} → {den.ma}. Lý do: {ly_do.strip()}",
                du_lieu_truoc={"vi_tri": tu.ma}, du_lieu_sau={"vi_tri": den.ma})


def vi_tri_trong_pham_vi(nguoi_dung, ma_quyen):
    """Vị trí thuộc các kho có đơn vị quản lý nằm trong phạm vi được giao.

    Kho chưa gán đơn vị quản lý chỉ hiện với người có phạm vi toàn chi nhánh.
    """
    from django.db.models import Q

    from apps.tai_khoan.phan_quyen import _pham_vi_cua, phan_cong_hieu_luc

    pham_vi = _pham_vi_cua(phan_cong_hieu_luc(nguoi_dung), ma_quyen)
    if pham_vi is None:
        return ViTri.objects.all()
    return ViTri.objects.filter(Q(kho__isnull=True, don_vi_quan_ly_id__in=pham_vi)
                                | Q(kho__don_vi_quan_ly_id__in=pham_vi))


# ---------------- Sơ đồ mặt bằng kho ----------------
# Sơ đồ là dữ liệu của chi nhánh (thay đổi khi sắp xếp lại kho), lưu ở trường ViTri.so_do của cấp Kho,
# nạp từ tệp JSON bằng lệnh `manage.py nap_so_do`. Cấu trúc:
#   {"khung": [x, y, rộng, cao],
#    "net":  [{"d": "<đường SVG: chỉ lệnh M L H V A Z và số>", "day": <độ dày nét>, "mo": true|false}],
#    "chu":  [{"x": .., "y": .., "noi_dung": "..", "co": <cỡ chữ>, "dam": true|false, "giua": true|false}],
#    "o":    [{"ma": "<mã vị trí thuộc kho>", "x": .., "y": .., "w": .., "h": .., "nhan": "K01"}],
#    "o_trong": [{"x": .., "y": .., "w": .., "h": ..}]}   # chỗ có kệ nhưng chưa có trong dữ liệu
import re  # noqa: E402

_DUONG_HOP_LE = re.compile(r"^[MLHVAZmlhvaz0-9 .,\-]{1,4000}$")
_TOI_DA_PHAN_TU = 3000


def _so(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and -100000 <= v <= 100000


def kiem_tra_so_do(kho, du_lieu):
    """Trả về danh sách lỗi (rỗng nếu hợp lệ). Không ghi gì."""
    loi = []
    if kho.loai != ViTri.Loai.KHO:
        return ["Sơ đồ chỉ gắn ở cấp Kho."]
    if not isinstance(du_lieu, dict):
        return ["Tệp sơ đồ phải là một đối tượng JSON."]
    thua = set(du_lieu) - {"khung", "net", "chu", "o", "o_trong"}
    if thua:
        loi.append("Khóa không hỗ trợ: " + ", ".join(sorted(thua)))
    khung = du_lieu.get("khung")
    if not (isinstance(khung, list) and len(khung) == 4 and all(_so(v) for v in khung) and khung[2] > 0 and khung[3] > 0):
        loi.append("'khung' phải là [x, y, rộng, cao] với rộng, cao > 0.")
    ds = {k: du_lieu.get(k, []) for k in ("net", "chu", "o", "o_trong")}
    for k, v in ds.items():
        if not isinstance(v, list):
            loi.append(f"'{k}' phải là danh sách.")
            ds[k] = []
    if sum(len(v) for v in ds.values()) > _TOI_DA_PHAN_TU:
        loi.append(f"Sơ đồ quá nhiều phần tử (tối đa {_TOI_DA_PHAN_TU}).")
        return loi
    for i, n in enumerate(ds["net"], 1):
        if not (isinstance(n, dict) and isinstance(n.get("d"), str) and _DUONG_HOP_LE.match(n["d"])
                and _so(n.get("day", 2)) and isinstance(n.get("mo", False), bool)):
            loi.append(f"Nét {i}: đường vẽ không hợp lệ.")
    for i, c in enumerate(ds["chu"], 1):
        if not (isinstance(c, dict) and _so(c.get("x")) and _so(c.get("y")) and isinstance(c.get("noi_dung"), str)
                and 0 < len(c["noi_dung"]) <= 80 and _so(c.get("co", 20))
                and isinstance(c.get("dam", False), bool) and isinstance(c.get("giua", False), bool)):
            loi.append(f"Chữ {i}: thiếu tọa độ hoặc nội dung (tối đa 80 ký tự).")
    ma_cua_kho = {m.upper(): pk for pk, m in ViTri.objects.filter(kho=kho).values_list("pk", "ma")}
    da_gap = set()
    for i, o in enumerate(ds["o"], 1):
        if not (isinstance(o, dict) and isinstance(o.get("ma"), str) and all(_so(o.get(k)) for k in "xywh")
                and o["w"] > 0 and o["h"] > 0 and isinstance(o.get("nhan", ""), str) and len(o.get("nhan", "")) <= 20):
            loi.append(f"Ô {i}: thiếu mã, tọa độ hoặc kích thước.")
            continue
        ma = o["ma"].strip().upper()
        if ma not in ma_cua_kho:
            loi.append(f"Ô {i}: mã {o['ma']} không phải vị trí của kho {kho.ma}.")
        elif ma in da_gap:
            loi.append(f"Ô {i}: mã {ma} vẽ hai lần.")
        da_gap.add(ma)
    for i, o in enumerate(ds["o_trong"], 1):
        if not (isinstance(o, dict) and all(_so(o.get(k)) for k in "xywh") and o["w"] > 0 and o["h"] > 0):
            loi.append(f"Ô trống {i}: thiếu tọa độ hoặc kích thước.")
    return loi


@transaction.atomic
def luu_so_do(kho, du_lieu, nguoi_dung):
    """Kiểm tra rồi lưu; việc sửa ViTri được ghi nhật ký tự động (theo_doi)."""
    kho = ViTri.objects.select_for_update().get(pk=kho.pk)
    loi = kiem_tra_so_do(kho, du_lieu)
    if loi:
        raise ValidationError(loi[:20])
    for o in du_lieu.get("o", []):
        o["ma"] = o["ma"].strip().upper()
    kho.so_do = du_lieu
    kho.save(update_fields=["so_do", "ngay_cap_nhat"])
    nhat_ky.ghi(NhatKyHeThong.HanhDong.NHAP_DU_LIEU, nguoi_dung=nguoi_dung, doi_tuong="kho.ViTri", doi_tuong_id=kho.pk,
                mo_ta=f"Nạp sơ đồ mặt bằng kho {kho.ma}: {len(du_lieu.get('o', []))} ô kệ")
    return kho


def so_lieu_so_do(kho, vi_tri_dang_xem=None):
    """Số hộp, hồ sơ trong kho, số tầng kệ của từng ô; ô nào chứa hoặc thuộc vị trí đang xem."""
    from django.db.models import Count

    from apps.ho_so.models import HoSo

    ds = list(ViTri.objects.filter(kho=kho).values("pk", "ma", "loai", "vi_tri_cha_id"))
    con = {}
    for v in ds:
        con.setdefault(v["vi_tri_cha_id"], []).append(v)
    cha = {v["pk"]: v["vi_tri_cha_id"] for v in ds}
    hop = dict(Hop.objects.filter(con_su_dung=True, vi_tri__kho=kho).values_list("vi_tri_id").annotate(n=Count("id")))
    hs = dict(HoSo.objects.filter(trang_thai=HoSo.TrangThai.TRONG_KHO, hop__vi_tri__kho=kho)
              .values_list("hop__vi_tri_id").annotate(n=Count("id")))
    theo_ma = {v["ma"].upper(): v for v in ds}

    def to_tien(pk):
        kq = set()
        while pk is not None and pk not in kq:
            kq.add(pk)
            pk = cha.get(pk)
        return kq

    dang_xem = to_tien(vi_tri_dang_xem.pk) if vi_tri_dang_xem is not None else set()
    kq = {}
    for o in (kho.so_do or {}).get("o", []):
        v = theo_ma.get(o["ma"])
        if v is None:
            continue
        cay, bien = [v], [v]
        while bien:
            bien = [c for b in bien for c in con.get(b["pk"], [])]
            cay += bien
        ids = {c["pk"] for c in cay}
        kq[o["ma"]] = {"pk": v["pk"], "hop": sum(hop.get(i, 0) for i in ids), "ho_so": sum(hs.get(i, 0) for i in ids),
                       "tang": sum(c["loai"] == ViTri.Loai.NGAN for c in cay),
                       "chon": bool(vi_tri_dang_xem) and vi_tri_dang_xem.pk != kho.pk
                       and (v["pk"] in dang_xem or vi_tri_dang_xem.pk in to_tien(v["pk"]))}
    return kq
