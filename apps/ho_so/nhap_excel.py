"""Nhập nhanh hồ sơ (đã có trên kệ) từ tệp Excel thẳng vào kho.

Dùng cho hồ sơ đang nằm sẵn trong kho mà chưa có trong hệ thống: mỗi dòng một hồ sơ, kèm nơi đặt
(số hộp/cặp/bìa hoặc mã tầng kệ). Hồ sơ ghi nguồn "Nhập dữ liệu cũ", trạng thái "Trong kho".

Thời hạn chỉ lấy từ chính tệp (cột "Thời hạn") hoặc từ danh mục theo cột "Mã loại"; không tự đoán.
Thiếu thông tin thì vẫn nhập nhưng gắn "cần rà soát". Lỗi chặn (thiếu mã, trùng mã, sai nơi đặt...) thì
không nhập dòng nào cho tới khi sửa tệp.
"""
import datetime

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.danh_muc.dich_vu import _khong_dau
from apps.danh_muc.models import BangDanhMuc, LoaiHoSo
from apps.kho.models import Hop, ViTri
from apps.nhat_ky.models import NhatKyHeThong
from apps.to_chuc.models import DonVi

from .models import HoSo, nam_cua
from .so_cu import _chu, _ngay_tu_o, doc_so_to, doc_thoi_han

TT = HoSo.TrangThai

# Tên cột (không dấu, chữ thường) -> khóa. Cột đánh dấu * là bắt buộc.
COT = {
    "ma ho so": "ma", "ma": "ma", "ky hieu thong tin": "ma",
    "tieu de": "tieu_de", "tieu de ho so": "tieu_de", "tieu de ho so/don vi bao quan": "tieu_de",
    "don vi": "don_vi", "ma don vi": "don_vi", "phong": "don_vi",
    "thoi gian bat dau": "bat_dau", "ngay bat dau": "bat_dau", "tu ngay": "bat_dau",
    "thoi gian ket thuc": "ket_thuc", "ngay ket thuc": "ket_thuc", "den ngay": "ket_thuc",
    "thoi han": "thoi_han", "thoi han bao quan": "thoi_han",
    "ma loai": "ma_loai", "ma loai (qd 1876)": "ma_loai", "muc qd 1876": "ma_loai",
    "so to": "so_to", "so to/so trang": "so_to", "so trang": "so_to",
    "noi dat": "noi_dat", "ma tang ke": "noi_dat", "so hop": "noi_dat", "vi tri": "noi_dat",
    "ghi chu": "ghi_chu",
}
BAT_BUOC = {"ma": "Mã hồ sơ", "tieu_de": "Tiêu đề", "don_vi": "Đơn vị", "noi_dat": "Nơi đặt"}
TIEU_DE_MAU = ["Mã hồ sơ", "Tiêu đề", "Đơn vị", "Thời gian bắt đầu", "Thời gian kết thúc", "Thời hạn",
               "Mã loại", "Số tờ", "Nơi đặt", "Ghi chú"]
TOI_DA_DONG = 5000


def _ten_cot(gia_tri):
    return COT.get(_khong_dau(str(gia_tri or "")).strip(" *:").strip())


def doc_tep(tep):
    """Đọc trang tính đầu tiên của tệp .xlsx -> danh sách dict (giữ nguyên kiểu ô: ngày, số, chữ)."""
    from openpyxl import load_workbook

    try:
        wb = load_workbook(tep, read_only=True, data_only=True)
    except Exception as e:  # tệp hỏng hoặc không phải xlsx
        raise ValidationError("Không đọc được tệp. Hãy lưu lại dạng Excel (.xlsx).") from e
    dong = list(wb.worksheets[0].iter_rows(values_only=True))
    wb.close()
    # Dòng tiêu đề: dòng đầu tiên (trong 10 dòng đầu) có cột "Mã hồ sơ" và "Tiêu đề"
    for i, r in enumerate(dong[:10]):
        tieu_de = [_ten_cot(c) for c in r]
        if "ma" in tieu_de and "tieu_de" in tieu_de:
            break
    else:
        raise ValidationError("Không thấy dòng tiêu đề cột (cần có cột 'Mã hồ sơ' và 'Tiêu đề'). Dùng tệp mẫu.")
    thieu = [ten for k, ten in BAT_BUOC.items() if k not in tieu_de]
    if thieu:
        raise ValidationError("Thiếu cột: " + ", ".join(thieu) + ".")
    ket_qua = []
    for so, r in enumerate(dong[i + 1:], start=i + 2):
        if not any(_chu(c) for c in r):
            continue
        d = {k: r[j] for j, k in enumerate(tieu_de) if k and j < len(r)}
        d["_dong"] = so
        ket_qua.append(d)
    if not ket_qua:
        raise ValidationError("Tệp không có dòng hồ sơ nào.")
    if len(ket_qua) > TOI_DA_DONG:
        raise ValidationError(f"Tệp có {len(ket_qua)} dòng; mỗi lần nhập tối đa {TOI_DA_DONG} dòng, hãy chia tệp.")
    return ket_qua


def _bang_danh_muc():
    """Danh mục dùng để tra 'Mã loại': bảng đang hiệu lực; nếu chưa có thì bảng nháp mới nhất (chỉ lấy thời hạn)."""
    hl = BangDanhMuc.objects.filter(trang_thai=BangDanhMuc.TrangThai.HIEU_LUC).order_by("-hieu_luc_tu").first()
    return hl or BangDanhMuc.objects.filter(trang_thai=BangDanhMuc.TrangThai.NHAP).order_by("-ngay_tao").first()


def kiem_tra(ds, *, ds_hop, ds_tang):
    """Kiểm tra toàn bộ, không ghi gì. Trả về (danh sách dòng đã chuẩn bị, danh sách lỗi chặn)."""
    from apps.kho.dich_vu import kiem_tra_noi_de_roi, tim_noi_dat

    loi, ket_qua = [], []
    don_vi = list(DonVi.objects.filter(con_hieu_luc=True))
    theo_ma = {d.ma.upper(): d for d in don_vi}
    theo_ten = {_khong_dau(d.ten): d for d in don_vi}
    bang = _bang_danh_muc()
    loai = {l.ma.upper(): l for l in LoaiHoSo.objects.filter(bang=bang)} if bang else {}
    trong_tep = {}
    for d in ds:
        n = d["_dong"]
        ma, tieu_de = _chu(d.get("ma")), _chu(d.get("tieu_de"))
        dv_chu, noi_chu = _chu(d.get("don_vi")), _chu(d.get("noi_dat"))
        thieu = [ten for k, ten in BAT_BUOC.items() if not _chu(d.get(k))]
        if thieu:
            loi.append(f"Dòng {n}: thiếu {', '.join(thieu)}.")
            continue
        if tieu_de.startswith("(Ví dụ"):
            loi.append(f"Dòng {n}: dòng ví dụ của tệp mẫu, hãy xóa trước khi nhập.")
            continue
        dv = theo_ma.get(dv_chu.upper()) or theo_ten.get(_khong_dau(dv_chu))
        if dv is None:
            loi.append(f"Dòng {n}: không có đơn vị '{dv_chu}' (ghi mã đơn vị, ví dụ KTNQ).")
            continue
        if len(ma) > 100:
            loi.append(f"Dòng {n}: mã hồ sơ quá dài.")
            continue
        khoa = (dv.pk, ma.upper())
        if khoa in trong_tep:
            loi.append(f"Dòng {n}: mã {ma} trùng với dòng {trong_tep[khoa]} của tệp.")
            continue
        trong_tep[khoa] = n
        try:
            noi = tim_noi_dat(noi_chu, ds_hop, ds_tang)
            if isinstance(noi, Hop):
                if not noi.con_su_dung:
                    raise ValidationError(f"{noi} đã ngừng sử dụng.")
            else:
                kiem_tra_noi_de_roi(noi)
        except ValidationError as e:
            loi.append(f"Dòng {n}: " + " ".join(e.messages))
            continue

        ra_soat = []
        bd_chu, bd = _ngay_tu_o(d.get("bat_dau")) if _chu(d.get("bat_dau")) else ("", None)
        kt_chu, kt = _ngay_tu_o(d.get("ket_thuc")) if _chu(d.get("ket_thuc")) else ("", None)
        if bd_chu and not bd:
            ra_soat.append(f"Thời gian bắt đầu '{bd_chu}' không đọc được.")
        if not kt:
            ra_soat.append(f"Thời gian kết thúc '{kt_chu}' không đọc được." if kt_chu
                           else "Thiếu thời gian kết thúc (cần để tính thời hạn).")
        if bd and kt and bd[1] > kt[1]:
            loi.append(f"Dòng {n}: thời gian bắt đầu sau thời gian kết thúc.")
            continue

        th_chu, ma_loai = _chu(d.get("thoi_han")), _chu(d.get("ma_loai"))
        lh = None
        if ma_loai:
            lh = loai.get(ma_loai.upper())
            if lh is None:
                loi.append(f"Dòng {n}: không có mã loại '{ma_loai}' trong danh mục hồ sơ.")
                continue
        if th_chu:
            th_loai, so_nam, hien_thi = doc_thoi_han(th_chu)
            if th_loai == LoaiHoSo.LoaiThoiHan.KHAC:
                ra_soat.append(f"Thời hạn '{th_chu}' không đọc được.")
            if lh and (th_loai, so_nam) != (lh.loai_thoi_han, lh.so_nam):
                loi.append(f"Dòng {n}: thời hạn '{th_chu}' khác thời hạn của mã loại {lh.ma} "
                           f"({lh.thoi_han_hien_thi}).")
                continue
        elif lh:
            th_loai, so_nam, hien_thi = lh.loai_thoi_han, lh.so_nam, lh.thoi_han_hien_thi
        else:
            th_loai, so_nam, hien_thi = LoaiHoSo.LoaiThoiHan.KHAC, None, ""
            ra_soat.append("Tệp không ghi thời hạn bảo quản.")

        so_to, lam_sach = doc_so_to(d.get("so_to"))
        if _chu(d.get("so_to")) and (so_to is None or lam_sach):
            ra_soat.append(f"Số tờ '{_chu(d.get('so_to'))}' cần kiểm tra lại.")

        ghi_chu = _chu(d.get("ghi_chu"))
        if lh and bang.trang_thai != BangDanhMuc.TrangThai.HIEU_LUC:
            ghi_chu = (ghi_chu + "\n" if ghi_chu else "") + f"Thời hạn theo mục {lh.ma} danh mục {bang.so_quyet_dinh}."
        ket_qua.append({
            "dong": n, "ma": ma, "tieu_de": tieu_de[:1000], "don_vi": dv, "noi": noi,
            "bat_dau": bd[0] if bd else "", "ket_thuc": kt[0] if kt else "", "nam_ket_thuc": kt[1] if kt else None,
            "thoi_han_loai": th_loai, "thoi_han_so_nam": so_nam, "thoi_han_hien_thi": (hien_thi or "")[:300],
            "loai_ho_so": lh if lh and bang.trang_thai == BangDanhMuc.TrangThai.HIEU_LUC else None,
            "so_to": so_to, "ghi_chu": ghi_chu, "ra_soat": ra_soat,
        })
    # Trùng với hồ sơ đã có trong hệ thống (cùng đơn vị, chưa hủy nhập)
    if ket_qua:
        from django.db.models.functions import Upper

        da_co = set(HoSo.objects.exclude(trang_thai=TT.HUY_NHAP).annotate(ma_hoa=Upper("ma"))
                    .filter(don_vi__in={k["don_vi"] for k in ket_qua},
                            ma_hoa__in={k["ma"].upper() for k in ket_qua}).values_list("don_vi_id", "ma_hoa"))
        for k in ket_qua:
            if (k["don_vi"].pk, k["ma"].upper()) in da_co:
                loi.append(f"Dòng {k['dong']}: mã {k['ma']} đã có trong đơn vị {k['don_vi'].ma}.")
    return ket_qua, loi


@transaction.atomic
def nhap(ds, *, ds_hop, ds_tang, nguoi_dung, ten_tep, sha256):
    """Kiểm tra lại rồi ghi tất cả hoặc không ghi gì. Trả về (số hồ sơ, số cần rà soát)."""
    from .dich_vu import _ghi, cap_nhat_tu_den, da_nhap_tep

    if da_nhap_tep(sha256):
        raise ValidationError("Tệp này đã được nhập trước đây (trùng nội dung). Không nhập lại để tránh trùng.")
    ket_qua, loi = kiem_tra(ds, ds_hop=ds_hop, ds_tang=ds_tang)
    if loi:
        raise ValidationError(loi[:20])
    moi = []
    for k in ket_qua:
        noi = k["noi"]
        h = HoSo(ma=k["ma"], tieu_de=k["tieu_de"], don_vi=k["don_vi"], thoi_gian_bat_dau=k["bat_dau"],
                 thoi_gian_ket_thuc=k["ket_thuc"], so_to_trang=k["so_to"], ghi_chu=k["ghi_chu"],
                 loai_ho_so=k["loai_ho_so"], nguon=HoSo.Nguon.DU_LIEU_CU, trang_thai=TT.TRONG_KHO,
                 hinh_thuc=HoSo.HinhThuc.GIAY, nguoi_tao=nguoi_dung, can_ra_soat="\n".join(k["ra_soat"]),
                 hop=noi if isinstance(noi, Hop) else None, vi_tri=noi if isinstance(noi, ViTri) else None,
                 so_cu_nguon=f"{ten_tep[:150]} · dòng {k['dong']}")
        h.thoi_han_loai, h.thoi_han_so_nam = k["thoi_han_loai"], k["thoi_han_so_nam"]
        h.thoi_han_hien_thi = k["thoi_han_hien_thi"]
        h.nam_ket_thuc = k["nam_ket_thuc"] or nam_cua(k["ket_thuc"])
        h.tinh_tim_kiem()
        moi.append(h)
    HoSo.objects.bulk_create(moi, batch_size=500)
    for hop in {k["noi"] for k in ket_qua if isinstance(k["noi"], Hop)}:
        cap_nhat_tu_den(hop)
    ra_soat = sum(bool(k["ra_soat"]) for k in ket_qua)
    _ghi(NhatKyHeThong.HanhDong.NHAP_DU_LIEU, nguoi_dung, nguoi_dung,
         f"Nhập {len(moi)} hồ sơ vào kho từ tệp Excel {ten_tep} ({ra_soat} hồ sơ cần rà soát)",
         du_lieu_sau={"so_ho_so": len(moi), "can_ra_soat": ra_soat, "tep": ten_tep, "sha256": sha256,
                      "id_dau": moi[0].pk, "id_cuoi": moi[-1].pk, "kieu": "nhap_kho_excel"})
    return len(moi), ra_soat


def tep_mau():
    """Tệp mẫu .xlsx (bytes): dòng tiêu đề, 2 dòng ví dụ ghi rõ là ví dụ, và trang hướng dẫn."""
    import io

    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Ho so"
    ws.append(TIEU_DE_MAU)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="F7E8EC")
    ws.append(["VD-KTNQ-CTKT-2013-0001", "(Ví dụ, xóa dòng này) Chứng từ kế toán ngày 02/01/2013", "KTNQ",
               datetime.date(2013, 1, 2), datetime.date(2013, 1, 2), "20 năm", "", 150, "VH-D01-K01-T01", ""])
    ws.append(["VD-KTNQ-HSTD-2015-0001", "(Ví dụ, xóa dòng này) Hồ sơ hết nợ tháng 01/2015", "KTNQ",
               "01/2015", "31/01/2015", "", "", "", "VH-KTNQ-0001", "Chưa rõ thời hạn: để trống"])
    for c in ("D", "E"):
        for o in ws[c][1:]:
            o.number_format = "DD/MM/YYYY"
    for c, w in zip("ABCDEFGHIJ", (26, 50, 10, 16, 16, 12, 10, 8, 18, 30)):
        ws.column_dimensions[c].width = w
    hd = wb.create_sheet("Huong dan")
    for dong in [
        ["Cột", "Bắt buộc", "Cách ghi"],
        ["Mã hồ sơ", "Có", "Mã in trên nhãn QR. Không trùng trong cùng đơn vị."],
        ["Tiêu đề", "Có", "Tiêu đề hồ sơ/đơn vị bảo quản."],
        ["Đơn vị", "Có", "Mã đơn vị trong hệ thống (VD: KTNQ) hoặc đúng tên đơn vị."],
        ["Thời gian bắt đầu / kết thúc", "Nên có", "Ngày (dd/mm/yyyy), tháng (mm/yyyy) hoặc năm. Thiếu kết thúc "
                                                     "thì hồ sơ gắn 'cần rà soát' vì chưa tính được thời hạn."],
        ["Thời hạn", "Nên có", "'Vĩnh viễn' hoặc 'N năm'. Để trống nếu chưa rõ (hồ sơ gắn 'cần rà soát')."],
        ["Mã loại", "Không", "Số, ký hiệu loại trong danh mục QĐ 1876 (VD: 1203). Có mã loại thì lấy thời hạn "
                             "theo danh mục; nếu ghi cả Thời hạn thì hai giá trị phải khớp."],
        ["Số tờ", "Không", "Số nguyên."],
        ["Nơi đặt", "Có", "Mã tầng kệ (để rời, VD: VH-D01-K01-T01) hoặc số hộp/cặp/bìa đã khai báo."],
        ["Ghi chú", "Không", ""],
        ["", "", "Dòng tiêu đề giữ nguyên. Xóa 2 dòng ví dụ trước khi nhập. Mỗi tệp nhập 1 lần."],
    ]:
        hd.append(dong)
    hd["A1"].font = hd["B1"].font = hd["C1"].font = Font(bold=True)
    hd.column_dimensions["A"].width, hd.column_dimensions["B"].width, hd.column_dimensions["C"].width = 28, 10, 90
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()
