"""Nhập mục lục văn bản (QT 2719 mẫu M02) từ tệp Excel (người dùng 17/12/2026).

Mỗi dòng của tệp là một văn bản của một hồ sơ (nhận diện bằng cột "Mã hồ sơ"); một tệp có thể chứa mục lục của
nhiều hồ sơ. Khi nhập từ trang của một hồ sơ thì mọi dòng vào hồ sơ đó và cột "Mã hồ sơ" không bắt buộc.

Nguyên tắc:
- Chỉ THÊM dòng mục lục, không sửa, không xóa dòng đã có.
- Kiểm tra toàn bộ tệp trước (xem trước, báo lỗi từng dòng); có một lỗi thì không ghi dòng nào.
- Không ghi trùng: Số TT đã có trong hồ sơ, hai dòng cùng Số TT, văn bản trùng nội dung (cùng số ký hiệu, ngày,
  trích yếu) đã có trong hồ sơ hoặc lặp trong tệp đều là lỗi; một tệp (cùng nội dung) chỉ nhập một lần.
- Ai được thêm: hồ sơ phòng đang lập (chưa gửi nộp lưu) do người có quyền lập hồ sơ của đơn vị; hồ sơ đã nộp lưu
  hoặc đang trong kho do cán bộ lưu trữ (quyền nhập dữ liệu cũ hoặc tiếp nhận nộp lưu) trong phạm vi đơn vị.
- Mọi lần nhập ghi nhật ký: một dòng cho mỗi hồ sơ được thêm mục lục và một dòng tóm tắt kèm mã băm của tệp.
"""
import datetime
import re

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max
from django.db.models.functions import Upper

from apps.danh_muc.dich_vu import _khong_dau
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.phan_quyen import co_quyen

from .models import HoSo, VanBanHoSo
from .so_cu import _chu
from .tep_mau import DAU_VI_DU, la_dong_vi_du, tao_tep

TT = HoSo.TrangThai
QUYEN_LAP, QUYEN_DU_LIEU_CU, QUYEN_TIEP_NHAN = "ho_so.lap_nop_luu", "ho_so.nhap_du_lieu_cu", "ho_so.tiep_nhan"
TOI_DA_DONG = 5000
TOI_DA_MOI_HO_SO = 500  # như giới hạn khi thêm tay trên trang lập hồ sơ (lap_ho_so.TOI_DA_VAN_BAN)

# Tên cột (không dấu, chữ thường, bỏ "(1)", "(2)"… và "- tự ghép") -> khóa.
COT = {
    "ma ho so": "ma", "ma": "ma", "ky hieu thong tin": "ma", "ma ho so (hoac stt tam)": "ma",
    "don vi": "don_vi", "ma don vi": "don_vi", "phong": "don_vi",
    "so tt": "stt", "stt": "stt", "so thu tu": "stt",
    "so va ky hieu van ban": "so_ky_hieu", "so va ky hieu": "so_ky_hieu", "so, ky hieu": "so_ky_hieu",
    "so ky hieu": "so_ky_hieu",
    "ngay van ban": "ngay", "ngay thang nam van ban": "ngay", "ngay": "ngay", "ngay, thang, nam van ban": "ngay",
    "ten loai va trich yeu noi dung van ban": "trich_yeu", "ten loai va trich yeu noi dung": "trich_yeu",
    "ten loai va trich yeu": "trich_yeu", "trich yeu": "trich_yeu", "trich yeu noi dung": "trich_yeu",
    "ten loai van ban": "ten_loai", "ten loai": "ten_loai",
    "tac gia van ban": "tac_gia", "tac gia": "tac_gia",
    "to so": "to_so", "to so/trang so": "to_so", "trang so": "to_so", "to so (van ban giay) / trang so": "to_so",
    "ghi chu": "ghi_chu",
    "ten khach hang": "ten_kh", "ho ten khach hang": "ten_kh", "khach hang": "ten_kh",
    "ma khach hang cif": "cif", "ma cif": "cif", "cif": "cif", "ma khach hang": "cif",
    "so tai khoan/hop dong": "so_tk", "so tai khoan": "so_tk", "so hop dong": "so_tk", "so tai khoan/so hop dong": "so_tk",
}
TIEU_DE_MAU = ["Mã hồ sơ", "Số TT", "Số và ký hiệu văn bản", "Ngày văn bản", "Tên loại và trích yếu nội dung",
               "Tác giả", "Tờ số", "Ghi chú", "Tên khách hàng", "Mã CIF", "Số tài khoản/hợp đồng", "Đơn vị"]
DO_DAI = {"so_ky_hieu": (100, "Số và ký hiệu"), "tac_gia": (300, "Tác giả"), "to_so": (20, "Tờ số"),
          "ghi_chu": (300, "Ghi chú")}


def _ten_cot(gia_tri):
    t = _khong_dau(str(gia_tri or "")).strip(" *:")
    t = re.sub(r"\s*-\s*tu ghep\s*$", "", t)
    t = re.sub(r"\s*\(\d+\)\s*", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return COT.get(t)


def doc_tep(tep):
    """Tìm trang tính có dòng tiêu đề mục lục (cột trích yếu) -> danh sách dict theo khóa chuẩn, giữ kiểu ô."""
    from openpyxl import load_workbook

    try:
        wb = load_workbook(tep, read_only=True, data_only=True)
    except Exception as e:  # tệp hỏng hoặc không phải xlsx
        raise ValidationError("Không đọc được tệp. Hãy lưu lại dạng Excel (.xlsx).") from e
    try:
        for ws in wb.worksheets:
            dong = list(ws.iter_rows(values_only=True))
            for i, r in enumerate(dong[:10]):
                tieu_de = [_ten_cot(c) for c in r]
                if ("trich_yeu" in tieu_de or "ten_loai" in tieu_de) and ("stt" in tieu_de or "ma" in tieu_de):
                    break
            else:
                continue
            ket_qua = []
            for so, r in enumerate(dong[i + 1:], start=i + 2):
                if not any(_chu(c) for c in r):
                    continue
                d = {}
                for j, k in enumerate(tieu_de):
                    if k and j < len(r) and k not in d:
                        d[k] = r[j]
                d["_dong"] = so
                ket_qua.append(d)
            if not ket_qua:
                raise ValidationError(f"Trang tính '{ws.title}' không có dòng văn bản nào.")
            if len(ket_qua) > TOI_DA_DONG:
                raise ValidationError(f"Tệp có {len(ket_qua)} dòng; mỗi lần nhập tối đa {TOI_DA_DONG} dòng, "
                                      "hãy chia tệp.")
            return ws.title, ket_qua
    finally:
        wb.close()
    raise ValidationError("Không thấy dòng tiêu đề cột mục lục (cần cột 'Tên loại và trích yếu nội dung' và "
                          "'Mã hồ sơ' hoặc 'Số TT'). Hãy dùng tệp mẫu.")


def _ngay(gia_tri):
    """-> (date | None, lỗi | '')."""
    if gia_tri in (None, ""):
        return None, ""
    if isinstance(gia_tri, datetime.datetime):
        return gia_tri.date(), ""
    if isinstance(gia_tri, datetime.date):
        return gia_tri, ""
    chu = _chu(gia_tri)
    m = re.fullmatch(r"(\d{1,2})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*(\d{4})", chu)
    if m:
        try:
            return datetime.date(int(m[3]), int(m[2]), int(m[1])), ""
        except ValueError:
            pass
    return None, f"ngày văn bản '{chu}' không đọc được (ghi đủ ngày dd/mm/yyyy, hoặc để trống)"


def _stt(gia_tri):
    """-> (số | None, lỗi | '')."""
    if gia_tri in (None, ""):
        return None, ""
    if isinstance(gia_tri, float) and gia_tri.is_integer():
        gia_tri = int(gia_tri)
    chu = _chu(gia_tri)
    if chu.isdigit() and 0 < int(chu) < 100000:
        return int(chu), ""
    return None, f"Số TT '{chu}' phải là số nguyên dương"


def _them_vao(trich_yeu, nhan, gia_tri):
    trich_yeu = trich_yeu.rstrip(" .")
    return f"{trich_yeu}. {nhan}: {gia_tri}" if trich_yeu else f"{nhan}: {gia_tri}"


def ly_do_khong_them(user, hs):
    """None nếu người dùng được thêm mục lục vào hồ sơ; ngược lại câu lý do."""
    if hs.trang_thai == TT.NHAP:
        from .lap_ho_so import sua_duoc

        if sua_duoc(user, hs):
            return None
        if not co_quyen(user, QUYEN_LAP, hs.don_vi_id):
            return "không có quyền lập hồ sơ của đơn vị này"
        return "hồ sơ đã gửi nộp lưu, đang chờ lưu trữ xử lý"
    if hs.trang_thai in (TT.DA_NOP_LUU, TT.TRONG_KHO):
        if co_quyen(user, QUYEN_DU_LIEU_CU, hs.don_vi_id) or co_quyen(user, QUYEN_TIEP_NHAN, hs.don_vi_id):
            return None
        return "hồ sơ đã nộp lưu: chỉ cán bộ lưu trữ được bổ sung mục lục"
    return f"hồ sơ ở trạng thái '{hs.get_trang_thai_display()}', không bổ sung mục lục"


def duoc_vao_trang(user):
    return any(co_quyen(user, q) for q in (QUYEN_LAP, QUYEN_DU_LIEU_CU, QUYEN_TIEP_NHAN))


def _tim_ho_so(ds, user, ho_so):
    """-> {(mã hoa, đơn vị hoa | ''): [HoSo]} cho các mã trong tệp, trong phạm vi xem của người dùng."""
    from .views import ho_so_trong_pham_vi

    if ho_so is not None:
        return {}
    ma = {_chu(d.get("ma")).upper() for d in ds if _chu(d.get("ma"))}
    theo_ma = {}
    for h in (ho_so_trong_pham_vi(user).annotate(ma_hoa=Upper("ma")).filter(ma_hoa__in=ma)
              .select_related("don_vi", "dot_nop_luu")):
        theo_ma.setdefault(h.ma_hoa, []).append(h)
    return theo_ma


def _khoa_noi_dung(so_ky_hieu, ngay, trich_yeu):
    return (_khong_dau(so_ky_hieu).replace(" ", ""), ngay, re.sub(r"\s+", " ", _khong_dau(trich_yeu)).rstrip(" ."))


def kiem_tra(ds, *, user, ho_so=None):
    """Kiểm tra toàn bộ, không ghi gì. -> (dòng hợp lệ, lỗi chặn). ho_so: nhập cho đúng một hồ sơ."""
    loi, ket_qua = [], []
    theo_ma = _tim_ho_so(ds, user, ho_so)
    ly_do = {}  # hs.pk -> lý do không được thêm (tính một lần)
    for d in ds:
        n = d["_dong"]
        ma, dv_chu = _chu(d.get("ma")), _chu(d.get("don_vi"))
        trich_yeu = _chu(d.get("trich_yeu")) or _chu(d.get("ten_loai"))
        if la_dong_vi_du(trich_yeu) or la_dong_vi_du(_chu(d.get("ten_loai"))):
            loi.append(f"Dòng {n}: dòng ví dụ của tệp mẫu, hãy xóa trước khi nhập.")
            continue
        if not trich_yeu:
            loi.append(f"Dòng {n}: thiếu Tên loại và trích yếu nội dung.")
            continue
        # Hồ sơ của dòng
        if ho_so is not None:
            if ma and ma.upper() != (ho_so.ma or "").upper():
                loi.append(f"Dòng {n}: mã hồ sơ '{ma}' khác hồ sơ đang nhập ({ho_so.ma or 'chưa có mã'}). "
                           "Để trống cột Mã hồ sơ hoặc ghi đúng mã.")
                continue
            hs = ho_so
        else:
            if not ma:
                loi.append(f"Dòng {n}: thiếu Mã hồ sơ.")
                continue
            ung_vien = theo_ma.get(ma.upper(), [])
            if dv_chu:
                ung_vien = [h for h in ung_vien if dv_chu.upper() == h.don_vi.ma.upper()
                            or _khong_dau(dv_chu) == _khong_dau(h.don_vi.ten)]
            if not ung_vien:
                loi.append(f"Dòng {n}: không tìm thấy hồ sơ mã '{ma}'" + (f" của đơn vị '{dv_chu}'" if dv_chu else "")
                           + " trong phạm vi bạn được xem.")
                continue
            if len(ung_vien) > 1:
                loi.append(f"Dòng {n}: mã '{ma}' có ở nhiều đơn vị ("
                           + ", ".join(sorted(h.don_vi.ma for h in ung_vien)) + "): ghi thêm cột Đơn vị.")
                continue
            hs = ung_vien[0]
        if hs.pk not in ly_do:
            ly_do[hs.pk] = ly_do_khong_them(user, hs)
        if ly_do[hs.pk]:
            loi.append(f"Dòng {n}: hồ sơ {hs.ma or hs.pk}: {ly_do[hs.pk]}.")
            continue

        canh_bao, loi_dong = [], []
        stt, e = _stt(d.get("stt"))
        if e:
            loi_dong.append(e)
        ngay, e = _ngay(d.get("ngay"))
        if e:
            loi_dong.append(e)
        gt = {k: _chu(d.get(k)) for k in ("so_ky_hieu", "tac_gia", "to_so", "ghi_chu")}
        ten_kh, cif, so_tk = _chu(d.get("ten_kh")), _chu(d.get("cif")), _chu(d.get("so_tk"))
        for k, o in (("cif", "Mã CIF"), ("so_tk", "Số tài khoản/hợp đồng")):
            if isinstance(d.get(k), (int, float)):
                canh_bao.append(f"Ô {o} đang là dạng số: nếu số có 0 ở đầu thì đã mất, nên để ô dạng Văn bản.")
        # Quy ước tìm theo khách hàng (báo cáo 14/12/2026): ghép vào trích yếu "… KH: <họ tên>. CIF: <mã>".
        if ten_kh and _khong_dau(ten_kh) not in _khong_dau(trich_yeu):
            trich_yeu = _them_vao(trich_yeu, "KH", ten_kh)
        if cif and cif not in trich_yeu:
            trich_yeu = _them_vao(trich_yeu, "CIF", cif)
        if so_tk:
            if not gt["so_ky_hieu"]:
                gt["so_ky_hieu"] = so_tk
            elif so_tk not in gt["so_ky_hieu"] and so_tk not in trich_yeu:
                trich_yeu = _them_vao(trich_yeu, "Số TK/HĐ", so_tk)
        for k, (toi_da, ten) in DO_DAI.items():
            if len(gt[k]) > toi_da:
                loi_dong.append(f"{ten} dài quá {toi_da} ký tự")
        if loi_dong:
            loi.append(f"Dòng {n}: " + "; ".join(loi_dong) + ".")
            continue
        ket_qua.append({"dong": n, "hs": hs, "stt": stt, "ngay": ngay, "trich_yeu": trich_yeu, **gt,
                        "canh_bao": canh_bao})

    # Số TT, trùng nội dung, giới hạn dòng: so với mục lục đã có của từng hồ sơ
    if ket_qua:
        id_hs = {k["hs"].pk for k in ket_qua}
        da_co_stt, da_co_nd, tong = {}, {}, {}
        for v in VanBanHoSo.objects.filter(ho_so_id__in=id_hs).only("ho_so_id", "stt", "so_ky_hieu", "ngay",
                                                                         "trich_yeu"):
            da_co_stt.setdefault(v.ho_so_id, set()).add(v.stt)
            da_co_nd.setdefault(v.ho_so_id, {})[_khoa_noi_dung(v.so_ky_hieu, v.ngay, v.trich_yeu)] = v.stt
            tong[v.ho_so_id] = tong.get(v.ho_so_id, 0) + 1
        stt_lon = {r["ho_so_id"]: r["m"] for r in VanBanHoSo.objects.filter(ho_so_id__in=id_hs)
                   .values("ho_so_id").annotate(m=Max("stt"))}
        stt_tep, nd_tep = {}, {}
        for k in ket_qua:  # Số TT ghi sẵn trước, để Số TT tự đánh không đè lên
            if k["stt"] is not None:
                stt_tep.setdefault(k["hs"].pk, {}).setdefault(k["stt"], k["dong"])
        sach = []
        for k in ket_qua:
            h, n = k["hs"].pk, k["dong"]
            ten_hs = k["hs"].ma or f"số {h}"
            if k["stt"] is None:
                k["stt"] = max([stt_lon.get(h) or 0, *stt_tep.get(h, {}).keys()]) + 1
                stt_tep.setdefault(h, {})[k["stt"]] = n
                k["stt_tu_dong"] = True
            elif stt_tep[h][k["stt"]] != n:
                loi.append(f"Dòng {n}: Số TT {k['stt']} trùng với dòng {stt_tep[h][k['stt']]} (cùng hồ sơ {ten_hs}).")
                continue
            if k["stt"] in da_co_stt.get(h, ()):
                loi.append(f"Dòng {n}: Số TT {k['stt']} đã có trong mục lục hồ sơ {ten_hs}.")
                continue
            khoa = _khoa_noi_dung(k["so_ky_hieu"], k["ngay"], k["trich_yeu"])
            if khoa in da_co_nd.get(h, {}):
                loi.append(f"Dòng {n}: văn bản này đã có trong mục lục hồ sơ {ten_hs} (Số TT {da_co_nd[h][khoa]}).")
                continue
            if khoa in nd_tep.setdefault(h, {}):
                loi.append(f"Dòng {n}: trùng nội dung với dòng {nd_tep[h][khoa]} của tệp.")
                continue
            nd_tep[h][khoa] = n
            tong[h] = tong.get(h, 0) + 1
            sach.append(k)
        for h, so in tong.items():
            if so > TOI_DA_MOI_HO_SO:
                hs = next(k["hs"] for k in ket_qua if k["hs"].pk == h)
                loi.append(f"Hồ sơ {hs.ma or h}: sau khi nhập sẽ có {so} dòng mục lục, quá {TOI_DA_MOI_HO_SO} dòng "
                           "cho một hồ sơ.")
        ket_qua = sach
    return ket_qua, loi


@transaction.atomic
def nhap(ds, *, user, ten_tep, sha256, ho_so=None):
    """Kiểm tra lại (khóa các hồ sơ liên quan) rồi ghi tất cả hoặc không ghi gì. -> (số dòng, số hồ sơ)."""
    from .dich_vu import _ghi, da_nhap_tep

    if da_nhap_tep(sha256):
        raise ValidationError("Tệp này đã được nhập trước đây (trùng nội dung). Không nhập lại để tránh trùng.")
    ket_qua, loi = kiem_tra(ds, user=user, ho_so=ho_so)
    if loi:
        raise ValidationError(loi[:20])
    if not ket_qua:
        raise ValidationError("Tệp không có dòng văn bản nào để nhập.")
    id_hs = sorted({k["hs"].pk for k in ket_qua})
    list(HoSo.objects.select_for_update(of=("self",)).filter(pk__in=id_hs).values_list("pk"))
    # Kiểm tra lại sau khi khóa: trạng thái, Số TT có thể vừa đổi bởi người khác.
    ket_qua, loi = kiem_tra(ds, user=user, ho_so=HoSo.objects.get(pk=ho_so.pk) if ho_so else None)
    if loi:
        raise ValidationError(loi[:20])
    moi = []
    for k in ket_qua:
        v = VanBanHoSo(ho_so=k["hs"], stt=k["stt"], so_ky_hieu=k["so_ky_hieu"], ngay=k["ngay"],
                       trich_yeu=k["trich_yeu"], tac_gia=k["tac_gia"], to_so=k["to_so"], ghi_chu=k["ghi_chu"],
                       nguoi_ghi=user)
        v.tinh_tim_kiem()  # bulk_create không gọi save()
        moi.append(v)
    VanBanHoSo.objects.bulk_create(moi, batch_size=500)
    theo_hs = {}
    for k in ket_qua:
        theo_hs.setdefault(k["hs"].pk, (k["hs"], []))[1].append(k["stt"])
    for hs, ds_stt in theo_hs.values():
        _ghi(NhatKyHeThong.HanhDong.TAO, user, hs,
             f"Nhập {len(ds_stt)} văn bản mục lục (M02) từ tệp Excel {ten_tep[:150]}: Số TT "
             f"{min(ds_stt)}–{max(ds_stt)}",
             du_lieu_sau={"so_van_ban": len(ds_stt), "stt": sorted(ds_stt), "tep": ten_tep, "sha256": sha256})
    _ghi(NhatKyHeThong.HanhDong.NHAP_DU_LIEU, user, user,
         f"Nhập {len(moi)} văn bản mục lục (M02) vào {len(theo_hs)} hồ sơ từ tệp Excel {ten_tep[:150]}",
         du_lieu_sau={"so_van_ban": len(moi), "so_ho_so": len(theo_hs), "ho_so": sorted(theo_hs), "tep": ten_tep,
                      "sha256": sha256, "kieu": "muc_luc_excel"})
    return len(moi), len(theo_hs)


def tep_mau():
    """Tệp mẫu .xlsx: dữ liệu ví dụ hư cấu (không có khách hàng thật)."""
    vd = f"{DAU_VI_DU} "
    return tao_tep(
        ten_trang="Muc luc",
        tieu_de=TIEU_DE_MAU,
        vi_du=[
            ["VD-KTNQ-PHT-2024-0001", 1, "VD0000000001", "04/12/2024", vd + "Giấy đề nghị phát hành thẻ ghi nợ nội địa",
             "Nguyễn Văn Ví Dụ - PGĐ", 1, "Bản gốc", "Trần Thị Mẫu", "0000000001", "", ""],
            ["VD-KTNQ-PHT-2024-0001", 2, "", "05/12/2024", vd + "Hợp đồng sử dụng thẻ",
             "Nguyễn Văn Ví Dụ - PGĐ", 3, "Bản gốc", "Công ty TNHH Ví Dụ", "0000000002", "VD0000000002", ""],
            ["VD-TH-HCCV-2024-0001", "", "01/QĐ-VD", "02/01/2024", vd + "Quyết định về việc thử nghiệm",
             "Giám đốc Chi nhánh Ví Dụ", 1, "Bản chính", "", "", "", "TH"],
        ],
        huong_dan=[
            ("Mã hồ sơ", "Có", "Mã hồ sơ (ký hiệu thông tin) đã có trên hệ thống, ví dụ HR-KTNQ-HSDV-2024-0009. "
                               "Một tệp có thể gồm mục lục của nhiều hồ sơ. Nhập từ trang của một hồ sơ thì để trống "
                               "cũng được."),
            ("Số TT", "Không", "Cột (1) mẫu M02. Để trống thì hệ thống đánh tiếp theo số lớn nhất đã có của hồ sơ. "
                               "Không được trùng Số TT đã có."),
            ("Số và ký hiệu văn bản", "Không", "Cột (2). Ví dụ 125/QĐ-NHNo-KH. Văn bản khách hàng: số tài khoản, "
                                               "số hợp đồng."),
            ("Ngày văn bản", "Không", "Cột (3). Đủ ngày dd/mm/yyyy."),
            ("Tên loại và trích yếu nội dung", "Có", "Cột (4). Tên loại văn bản và trích yếu nội dung."),
            ("Tác giả", "Không", "Cột (5). Văn bản Agribank: họ tên, chức vụ người ký; văn bản ngoài: tên đơn vị "
                                 "ban hành."),
            ("Tờ số", "Không", "Cột (6). Số tờ bắt đầu của văn bản trong hồ sơ."),
            ("Ghi chú", "Không", "Cột (7). Bản gốc, bản sao, có ảnh, quyển…"),
            ("Tên khách hàng", "Không", "Có thì được ghép vào trích yếu dạng '… KH: <họ tên>' để tìm theo tên khách "
                                        "hàng. Họ tên đầy đủ, có dấu. Không ghi số căn cước, điện thoại, địa chỉ."),
            ("Mã CIF", "Không", "Có thì ghép vào trích yếu dạng '… CIF: <mã>'. Ô dạng Văn bản để giữ số 0 đầu."),
            ("Số tài khoản/hợp đồng", "Không", "Nếu cột Số và ký hiệu trống thì điền vào đó; nếu khác thì ghép vào "
                                               "trích yếu."),
            ("Đơn vị", "Không", "Mã đơn vị (ví dụ KTNQ). Chỉ cần khi cùng một mã hồ sơ có ở nhiều đơn vị."),
        ],
        do_rong=[24, 8, 18, 13, 55, 26, 7, 12, 22, 15, 18, 8],
        cot_chu=[2, 3, 9, 10],
        ghi_chu_cuoi="Chỉ THÊM dòng mục lục; không sửa, không xóa dòng đã có. Hồ sơ đang lập: người lập hồ sơ của "
                     "phòng nhập. Hồ sơ đã nộp lưu, trong kho: cán bộ lưu trữ nhập.",
    )
