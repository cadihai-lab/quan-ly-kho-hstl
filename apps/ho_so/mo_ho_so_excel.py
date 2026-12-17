"""Mở nhiều hồ sơ (bìa M01, QT 2719 Điều 5 Bước 1) cùng lúc từ tệp Excel (người dùng 17/12/2026).

Mỗi dòng của tệp là một hồ sơ phòng mở để lập: đơn vị, loại hồ sơ theo danh mục đang hiệu lực, tiêu đề, ngày mở,
hình thức, ghi chú. Kết quả giống hệt bấm "Mở hồ sơ mới" từng cái: hồ sơ "Đơn vị đang lập", chưa có mã (ký hiệu
thông tin do cán bộ lưu trữ ghi khi tiếp nhận, quyết định 05/12/2026), thời hạn lấy theo danh mục.

Nguyên tắc (như các chỗ nhập Excel khác):
- Đọc được mọi định dạng bảng tính thường gặp (doc_bang.py).
- Kiểm tra cả tệp trước, cho xem trước; có một lỗi thì chưa ghi gì. Mỗi lỗi chỉ rõ dòng, cột (chữ cột như trong
  Excel), giá trị đang ghi, sai gì và sửa thế nào.
- Không mở trùng: hai dòng cùng đơn vị, loại, tiêu đề; hoặc đơn vị đã có hồ sơ đang lập cùng loại và tiêu đề.
- Một tệp (cùng nội dung) chỉ nhập một lần. Mọi hồ sơ mở ra đều ghi nhật ký, kèm một dòng tóm tắt có mã băm tệp.
"""
import datetime
import re
import unicodedata

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.danh_muc.dich_vu import _khong_dau
from apps.danh_muc.models import BangDanhMuc, LoaiHoSo
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.phan_quyen import don_vi_trong_pham_vi

from .doc_bang import doc_bang, ten_cot_excel
from .models import HoSo
from .tep_mau import DAU_VI_DU, la_dong_vi_du, tao_tep

TT = HoSo.TrangThai
QUYEN_LAP = "ho_so.lap_nop_luu"
TOI_DA_DONG = 1000
TOI_DA_TIEU_DE = 2000

COT = {
    "don vi": "don_vi", "ma don vi": "don_vi", "ten don vi": "don_vi", "phong": "don_vi",
    "don vi hinh thanh ho so": "don_vi", "phong ban": "don_vi",
    "ma loai ho so": "loai", "ma loai": "loai", "loai ho so": "loai", "loai ho so theo danh muc": "loai",
    "so va ky hieu ho so": "loai", "so ky hieu": "loai", "so ky hieu danh muc": "loai", "muc qd 1876": "loai",
    "ma danh muc": "loai",
    "tieu de ho so": "tieu_de", "tieu de": "tieu_de", "ten ho so": "tieu_de",
    "tieu de ho so/don vi bao quan": "tieu_de",
    "ngay mo": "ngay_mo", "ngay mo ho so": "ngay_mo",
    "hinh thuc": "hinh_thuc",
    "ghi chu": "ghi_chu",
    # Có trong tệp thì bỏ qua (kèm lưu ý), không báo lỗi:
    "ma ho so": "ma", "ky hieu thong tin": "ma", "stt": "stt", "so tt": "stt", "so thu tu": "stt",
}
TEN_COT = {"don_vi": "Đơn vị", "loai": "Mã loại hồ sơ", "tieu_de": "Tiêu đề hồ sơ", "ngay_mo": "Ngày mở",
           "hinh_thuc": "Hình thức", "ghi_chu": "Ghi chú"}
TIEU_DE_MAU = ["Đơn vị", "Mã loại hồ sơ (danh mục)", "Tiêu đề hồ sơ", "Ngày mở", "Hình thức", "Ghi chú"]


def _ten_cot(gia_tri):
    t = _khong_dau(str(gia_tri or "")).replace("\n", " ")
    t = re.sub(r"\s+", " ", t).strip(" *:.")
    if t in COT:
        return COT[t]
    t2 = re.sub(r"\s*\([^)]*\)\s*", " ", t)
    t2 = re.sub(r"\s+", " ", t2).strip(" *:.")
    return COT.get(t2)


def _chu(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    # NFC: chữ gõ kiểu "Unicode tổ hợp" (VNI, một số bộ gõ) gộp về dựng sẵn để so khớp, tìm kiếm đúng
    return re.sub(r"[ \t\xa0]+", " ", unicodedata.normalize("NFC", str(v))).strip()


class Loi:
    """Một lỗi trong tệp: chỉ rõ chỗ sai để người dùng sửa."""

    def __init__(self, dong, cot, ten_cot, gia_tri, loi, cach_sua=""):
        self.dong, self.cot, self.ten_cot, self.loi, self.cach_sua = dong, cot, ten_cot, loi, cach_sua
        self.gia_tri = "" if gia_tri is None else (gia_tri.strftime("%d/%m/%Y") if isinstance(
            gia_tri, (datetime.date, datetime.datetime)) else str(gia_tri))[:120]

    @property
    def o(self):
        return f"{self.cot}{self.dong}" if self.cot and self.dong else ""

    def __str__(self):
        cho = f"Dòng {self.dong}" if self.dong else "Tệp"
        if self.cot:
            cho += f", cột {self.cot} ({self.ten_cot})"
        s = f"{cho}: {self.loi}"
        if self.gia_tri:
            s += f" (đang ghi: '{self.gia_tri}')"
        return s + (f". Cách sửa: {self.cach_sua}" if self.cach_sua else "")


# ---------------- Đọc tệp ----------------

def doc_tep(noi_dung, ten_tep):
    """-> dict: ten_trang, cot {khóa: chỉ số cột}, tieu_de_goc (dòng tiêu đề), dong_tieu_de, ds [dict], bo_qua [tên cột].

    Tìm trang tính đầu tiên có dòng tiêu đề (trong 15 dòng đầu) gồm cột Tiêu đề hồ sơ và cột Mã loại hoặc Đơn vị.
    """
    trang = doc_bang(noi_dung, ten_tep)
    for ten_trang, dong in trang:
        for so, r in dong[:15]:
            khoa = [_ten_cot(c) for c in r]
            if "tieu_de" in khoa and ("loai" in khoa or "don_vi" in khoa):
                break
        else:
            continue
        cot = {}
        for j, k in enumerate(khoa):
            if k and k not in cot:
                cot[k] = j
        if "loai" not in cot:
            co = ", ".join(f"{ten_cot_excel(j)} '{_chu(c)}'" for j, c in enumerate(r) if _chu(c))
            raise ValidationError(f"Trang tính '{ten_trang}', dòng tiêu đề {so}: thiếu cột 'Mã loại hồ sơ (danh mục)'. "
                                  f"Tệp đang có các cột: {co}. Hãy thêm cột này hoặc dùng tệp mẫu.")
        ds = []
        for so_dong, gia_tri in dong:
            if so_dong <= so or not any(_chu(c) for c in gia_tri):
                continue
            d = {k: (gia_tri[j] if j < len(gia_tri) else None) for k, j in cot.items()}
            d["_dong"], d["_goc"] = so_dong, list(gia_tri)
            ds.append(d)
        if not ds:
            raise ValidationError(f"Trang tính '{ten_trang}' có dòng tiêu đề (dòng {so}) nhưng không có dòng hồ sơ "
                                  "nào bên dưới.")
        if len(ds) > TOI_DA_DONG:
            raise ValidationError(f"Tệp có {len(ds)} dòng hồ sơ; mỗi lần mở tối đa {TOI_DA_DONG} hồ sơ, hãy chia tệp.")
        return {"ten_trang": ten_trang, "cot": cot, "tieu_de_goc": list(r), "dong_tieu_de": so, "ds": ds,
                "bo_qua": [TEN_COT.get(k, {"ma": "Mã hồ sơ", "stt": "STT"}.get(k, k)) for k in ("ma", "stt")
                           if k in cot]}
    ten_cac_trang = ", ".join(f"'{t}'" for t, _ in trang)
    raise ValidationError("Không thấy dòng tiêu đề cột trong tệp (trang tính: " + ten_cac_trang + "). Cần có cột "
                          "'Tiêu đề hồ sơ' và cột 'Mã loại hồ sơ (danh mục)' ở một trong 15 dòng đầu. "
                          "Hãy tải file Excel mẫu và điền theo mẫu.")


# ---------------- Kiểm tra ----------------

def danh_muc_hieu_luc():
    return list(LoaiHoSo.objects.filter(bang__trang_thai=BangDanhMuc.TrangThai.HIEU_LUC).order_by("stt"))


def _tim_loai(chu, theo_ma, ds_loai):
    """-> (LoaiHoSo | None, lưu ý | '', lỗi | '')."""
    ma = re.sub(r"\s+", "", chu).upper()
    if ma in theo_ma:
        return theo_ma[ma], "", ""
    m = re.match(r"^\s*([0-9A-Za-z.\-/]+)\s*[-–:·.)]\s+\S", chu)  # "101 - Tên loại…"
    if m and m[1].upper() in theo_ma:
        return theo_ma[m[1].upper()], "", ""
    t = _khong_dau(chu)
    if len(t) >= 6:
        khop = [l for l in ds_loai if _khong_dau(l.ten).startswith(t) or _khong_dau(l.ten) == t]
        if len(khop) == 1:
            return khop[0], f"Ghi tên loại; đã hiểu là mã {khop[0].ma}.", ""
        if len(khop) > 1:
            return None, "", ("tên loại này khớp nhiều mã trong danh mục: " +
                              ", ".join(l.ma for l in khop[:5]) + ("…" if len(khop) > 5 else ""))
    return None, "", "không có mã loại này trong danh mục hồ sơ đang hiệu lực"


def _ngay(v, hom_nay):
    """-> (date | None, lỗi | '')."""
    if isinstance(v, datetime.datetime):
        return v.date(), ""
    if isinstance(v, datetime.date):
        return v, ""
    if isinstance(v, (int, float)) and 20000 < v < 80000:  # số ngày kiểu Excel trong tệp CSV
        return datetime.date(1899, 12, 30) + datetime.timedelta(days=int(v)), ""
    chu = _chu(v)
    m = re.fullmatch(r"(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*(\d{4})", chu)
    if m:
        try:
            return datetime.date(int(m[3]), int(m[2]), int(m[1])), ""
        except ValueError:
            return None, "ngày không có thật"
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T].*)?", chu)
    if m:
        try:
            return datetime.date(int(m[1]), int(m[2]), int(m[3])), ""
        except ValueError:
            return None, "ngày không có thật"
    return None, "không đọc được ngày"


def kiem_tra(du_lieu, *, user):
    """Kiểm tra cả tệp, không ghi gì. -> (dòng hợp lệ, [Loi])."""
    cot, ds = du_lieu["cot"], du_lieu["ds"]
    hom_nay = timezone.localdate()
    loi, ket_qua = [], []
    ds_loai = danh_muc_hieu_luc()
    if not ds_loai:
        return [], [Loi(None, "", "", None, "Chưa có danh mục hồ sơ đang hiệu lực nên chưa mở hồ sơ được.",
                        "Cán bộ lưu trữ ghi nhận ban hành danh mục hồ sơ trước (trang Danh mục hồ sơ).")]
    theo_ma = {re.sub(r"\s+", "", l.ma).upper(): l for l in ds_loai}
    pham_vi = list(don_vi_trong_pham_vi(user, QUYEN_LAP).filter(con_hieu_luc=True))
    dv_mac_dinh = (pham_vi[0] if len(pham_vi) == 1 else
                   next((d for d in pham_vi if d.pk == user.don_vi_id), None))
    theo_ma_dv = {d.ma.upper(): d for d in pham_vi}
    theo_ten_dv = {}
    for d in pham_vi:
        t = _khong_dau(d.ten)
        theo_ten_dv.setdefault(t, d)
        theo_ten_dv.setdefault(re.sub(r"^(phong|to|bo phan)\s+", "", t), d)

    def c(k):
        return ten_cot_excel(cot[k]) if k in cot else ""

    def them_loi(n, k, gia_tri, chu, cach_sua=""):
        loi.append(Loi(n, c(k), TEN_COT.get(k, ""), gia_tri, chu, cach_sua))

    for d in ds:
        n, co_loi, luu_y = d["_dong"], False, []
        tieu_de = re.sub(r"\s+", " ", _chu(d.get("tieu_de")))
        if la_dong_vi_du(tieu_de) or la_dong_vi_du(_chu(d.get("ghi_chu"))):
            them_loi(n, "tieu_de", tieu_de, "dòng ví dụ của tệp mẫu", "Xóa dòng này khỏi tệp.")
            continue
        # Tiêu đề
        if not tieu_de:
            them_loi(n, "tieu_de", None, "thiếu tiêu đề hồ sơ", "Ghi tiêu đề hồ sơ (bắt buộc).")
            co_loi = True
        elif len(tieu_de) > TOI_DA_TIEU_DE:
            them_loi(n, "tieu_de", tieu_de[:60] + "…", f"tiêu đề dài {len(tieu_de)} ký tự, quá {TOI_DA_TIEU_DE}",
                     "Rút gọn tiêu đề.")
            co_loi = True
        # Đơn vị
        dv_chu = _chu(d.get("don_vi"))
        dv = None
        if not dv_chu:
            if dv_mac_dinh is None:
                them_loi(n, "don_vi", None, "thiếu đơn vị (bạn được lập hồ sơ cho nhiều đơn vị)",
                         "Ghi mã đơn vị, ví dụ " + ", ".join(sorted(theo_ma_dv)[:4]) + ".")
                co_loi = True
            else:
                dv = dv_mac_dinh
                if "don_vi" in cot:
                    luu_y.append(f"Để trống đơn vị: lấy {dv.ma}.")
        else:
            t = _khong_dau(dv_chu)
            dv = theo_ma_dv.get(dv_chu.upper()) or theo_ten_dv.get(t) or theo_ten_dv.get(
                re.sub(r"^(phong|to|bo phan)\s+", "", t))
            if dv is None:
                from apps.to_chuc.models import DonVi

                co_that = DonVi.objects.filter(ma__iexact=dv_chu).first()
                if co_that is not None and not co_that.con_hieu_luc:
                    them_loi(n, "don_vi", dv_chu, "đơn vị này đã thôi hoạt động (sáp nhập)",
                             "Ghi mã đơn vị hiện nay.")
                elif co_that is not None:
                    them_loi(n, "don_vi", dv_chu, "bạn không có quyền lập hồ sơ cho đơn vị này",
                             "Chỉ ghi đơn vị của bạn: " + ", ".join(sorted(theo_ma_dv)[:6]) + ".")
                else:
                    them_loi(n, "don_vi", dv_chu, "không có đơn vị này",
                             "Ghi đúng mã đơn vị: " + ", ".join(sorted(theo_ma_dv)[:6]) + ".")
                co_loi = True
        # Loại hồ sơ
        loai_chu = _chu(d.get("loai"))
        loai = None
        if not loai_chu:
            them_loi(n, "loai", None, "thiếu mã loại hồ sơ",
                     "Chọn mã ở trang 'Danh muc loai' trong tệp mẫu (ví dụ " + ds_loai[0].ma + ").")
            co_loi = True
        else:
            loai, lu, e = _tim_loai(loai_chu, theo_ma, ds_loai)
            if e:
                them_loi(n, "loai", loai_chu, e, "Chép đúng mã ở trang 'Danh muc loai' của tệp mẫu.")
                co_loi = True
            elif lu:
                luu_y.append(lu)
        # Ngày mở
        v = d.get("ngay_mo")
        if v in (None, "") or _chu(v) == "":
            ngay = hom_nay
            luu_y.append("Để trống ngày mở: lấy hôm nay.")
        else:
            ngay, e = _ngay(v, hom_nay)
            if e:
                them_loi(n, "ngay_mo", v, e, "Ghi ngày dạng dd/mm/yyyy, ví dụ 05/01/2026.")
                co_loi = True
            elif ngay > hom_nay:
                them_loi(n, "ngay_mo", v, "ngày mở sau hôm nay", "Ghi ngày đã bắt đầu công việc, không ghi ngày tới.")
                co_loi = True
            elif ngay.year < 1945:
                them_loi(n, "ngay_mo", v, "năm quá xa", "Kiểm tra lại năm (4 chữ số).")
                co_loi = True
        # Hình thức
        ht = _khong_dau(_chu(d.get("hinh_thuc")))
        if ht in ("", "giay", "g", "ban giay", "paper"):
            hinh_thuc = HoSo.HinhThuc.GIAY
        elif ht in ("dien tu", "dt", "e", "so", "ban dien tu", "file"):
            hinh_thuc = HoSo.HinhThuc.DIEN_TU
        else:
            them_loi(n, "hinh_thuc", d.get("hinh_thuc"), "hình thức không hợp lệ",
                     "Ghi 'Giấy' hoặc 'Điện tử' (để trống là Giấy).")
            co_loi = True
        ghi_chu = _chu(d.get("ghi_chu"))
        if len(ghi_chu) > 2000:
            them_loi(n, "ghi_chu", ghi_chu[:60] + "…", "ghi chú quá 2.000 ký tự", "Rút gọn ghi chú.")
            co_loi = True
        if co_loi:
            continue
        ket_qua.append({"dong": n, "don_vi": dv, "loai": loai, "tieu_de": tieu_de, "ngay_mo": ngay,
                        "hinh_thuc": hinh_thuc, "ghi_chu": ghi_chu, "luu_y": luu_y})

    # Trùng trong tệp và trùng với hồ sơ đang lập
    if ket_qua:
        def khoa(dv_id, loai_id, td):
            return dv_id, loai_id, re.sub(r"\s+", " ", _khong_dau(td)).strip(" .")

        da_co = {}
        for h in HoSo.objects.filter(trang_thai=TT.NHAP, don_vi__in={k["don_vi"].pk for k in ket_qua}).only(
                "pk", "don_vi_id", "loai_ho_so_id", "tieu_de", "ngay_mo"):
            da_co.setdefault(khoa(h.don_vi_id, h.loai_ho_so_id, h.tieu_de), h)
        trong_tep, sach = {}, []
        for k in ket_qua:
            kh = khoa(k["don_vi"].pk, k["loai"].pk, k["tieu_de"])
            if kh in trong_tep:
                them_loi(k["dong"], "tieu_de", k["tieu_de"][:80],
                         f"trùng với dòng {trong_tep[kh]} (cùng đơn vị, loại và tiêu đề)",
                         "Xóa một trong hai dòng, hoặc ghi tiêu đề khác nhau.")
                continue
            trong_tep[kh] = k["dong"]
            if kh in da_co:
                h = da_co[kh]
                them_loi(k["dong"], "tieu_de", k["tieu_de"][:80],
                         "đơn vị đã có hồ sơ đang lập cùng loại và tiêu đề" +
                         (f" (mở ngày {h.ngay_mo:%d/%m/%Y})" if h.ngay_mo else ""),
                         "Không mở lại; nếu là hồ sơ khác thì ghi tiêu đề khác (ví dụ thêm năm).")
                continue
            sach.append(k)
        ket_qua = sach
    loi.sort(key=lambda x: (x.dong or 0, x.cot or ""))
    return ket_qua, loi


# ---------------- Ghi ----------------

@transaction.atomic
def nhap(du_lieu, *, user, ten_tep, sha256):
    """Kiểm tra lại rồi mở tất cả hồ sơ hoặc không mở hồ sơ nào. -> danh sách HoSo đã mở."""
    from .dich_vu import _ghi, _khoa_danh_so, chuan_bi_ho_so_moi, da_nhap_tep

    _khoa_danh_so()  # tuần tự hóa hai lần nhập cùng lúc (cùng tệp hoặc cùng tiêu đề)
    if da_nhap_tep(sha256):
        raise ValidationError("Tệp này đã được nhập trước đây (trùng nội dung). Không nhập lại để tránh mở trùng.")
    ket_qua, loi = kiem_tra(du_lieu, user=user)
    if loi:
        raise ValidationError([str(x) for x in loi[:20]])
    if not ket_qua:
        raise ValidationError("Tệp không có dòng hồ sơ nào để mở.")
    moi = []
    for k in ket_qua:
        hs = HoSo(don_vi=k["don_vi"], loai_ho_so=k["loai"], tieu_de=k["tieu_de"], ngay_mo=k["ngay_mo"],
                  hinh_thuc=k["hinh_thuc"], ghi_chu=k["ghi_chu"], trang_thai=TT.NHAP, nguoi_tao=user)
        chuan_bi_ho_so_moi(hs)
        try:
            hs.full_clean()
        except ValidationError as e:
            raise ValidationError(f"Dòng {k['dong']}: " + " ".join(e.messages)) from e
        hs.save()
        _ghi(NhatKyHeThong.HanhDong.TAO, user, hs,
             f"Mở hồ sơ (M01) từ tệp Excel {ten_tep[:120]}, dòng {k['dong']}: {hs.tieu_de[:200]}")
        moi.append(hs)
    _ghi(NhatKyHeThong.HanhDong.NHAP_DU_LIEU, user, user,
         f"Mở {len(moi)} hồ sơ (M01) từ tệp Excel {ten_tep[:150]}",
         du_lieu_sau={"so_ho_so": len(moi), "ho_so": [h.pk for h in moi][:1000], "tep": ten_tep,
                      "sha256": sha256, "kieu": "mo_ho_so_excel"})
    return moi


# ---------------- Tệp mẫu, tệp đánh dấu lỗi ----------------

def tep_mau(user):
    """Tệp mẫu .xlsx: trang nhập (có ô chọn đơn vị, mã loại), trang danh mục loại đang hiệu lực, trang đơn vị."""
    ds_loai = danh_muc_hieu_luc()
    pham_vi = sorted(don_vi_trong_pham_vi(user, QUYEN_LAP).filter(con_hieu_luc=True), key=lambda d: d.ma)
    dv_vd = next((d.ma for d in pham_vi if d.pk == user.don_vi_id), pham_vi[0].ma if pham_vi else "TH")
    l1 = ds_loai[0].ma if ds_loai else "101"
    l2 = ds_loai[1].ma if len(ds_loai) > 1 else l1
    vd = f"{DAU_VI_DU} "
    nam = timezone.localdate().year
    return tao_tep(
        ten_trang="Mo ho so",
        tieu_de=TIEU_DE_MAU,
        vi_du=[
            [dv_vd, l1, vd + f"Hồ sơ hội nghị tổng kết năm {nam} của Chi nhánh Ví Dụ", datetime.date(nam, 1, 5),
             "Giấy", ""],
            [dv_vd, l2, vd + f"Tập công văn đi năm {nam}", datetime.date(nam, 1, 2), "Giấy", "Ví dụ ghi chú"],
        ],
        huong_dan=[
            ("Đơn vị", "Không", "Mã đơn vị (phòng) lập hồ sơ, chọn trong danh sách ở ô hoặc xem trang 'Don vi'. "
                                "Để trống thì lấy đơn vị của bạn."),
            ("Mã loại hồ sơ (danh mục)", "Có", "Số và ký hiệu hồ sơ trong danh mục đang hiệu lực, chọn trong danh "
                                               "sách ở ô hoặc chép từ trang 'Danh muc loai'. Thời hạn bảo quản tự "
                                               "lấy theo danh mục."),
            ("Tiêu đề hồ sơ", "Có", "Tiêu đề hồ sơ như ghi trên bìa M01."),
            ("Ngày mở", "Không", "Ngày bắt đầu công việc, dd/mm/yyyy. Để trống thì lấy ngày nhập. Không ghi ngày tới."),
            ("Hình thức", "Không", "Giấy hoặc Điện tử. Để trống là Giấy."),
            ("Ghi chú", "Không", "Ghi chú thêm (nếu có)."),
        ],
        do_rong=[12, 22, 70, 13, 11, 30],
        cot_chu=[0, 1],
        cot_ngay=[3],
        trang_them=[
            ("Danh muc loai", ["Mã loại", "Tên loại hồ sơ", "Thời hạn bảo quản"],
             [[l.ma, l.ten, l.thoi_han_hien_thi] for l in ds_loai], [14, 90, 25]),
            ("Don vi", ["Mã đơn vị", "Tên đơn vị"], [[d.ma, d.ten] for d in pham_vi], [14, 60]),
        ],
        o_chon={1: ("Danh muc loai", len(ds_loai)), 0: ("Don vi", len(pham_vi))},
        ghi_chu_cuoi="Mỗi dòng mở một hồ sơ đang lập (như bấm 'Mở hồ sơ mới'). Mã hồ sơ (ký hiệu thông tin) do cán "
                     "bộ lưu trữ ghi khi tiếp nhận, không ghi ở đây. Không mở trùng hồ sơ đang lập cùng đơn vị, loại "
                     "và tiêu đề. Đọc được tệp .xlsx, .xls, .ods, .csv.",
    )


def tep_danh_dau_loi(du_lieu, loi):
    """Chép lại trang tính (dòng tiêu đề và các dòng hồ sơ, ĐÚNG số dòng, đúng cột như tệp gốc), tô đỏ ô sai kèm
    chú thích, thêm cột 'Lỗi cần sửa' ở cuối. Người dùng sửa ngay trên tệp này rồi tải lên lại."""
    import io

    from openpyxl import Workbook
    from openpyxl.comments import Comment
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import column_index_from_string, get_column_letter

    do, vang = PatternFill("solid", fgColor="F8D7DA"), PatternFill("solid", fgColor="FFF3CD")
    theo_dong = {}
    for x in loi:
        theo_dong.setdefault(x.dong, []).append(x)
    goc = du_lieu["tieu_de_goc"]
    so_cot = max([len(goc)] + [len(d["_goc"]) for d in du_lieu["ds"]])
    while so_cot and all(_chu(d["_goc"][so_cot - 1]) == "" for d in du_lieu["ds"] if len(d["_goc"]) >= so_cot) \
            and (so_cot > len(goc) or _chu(goc[so_cot - 1]) == ""):
        so_cot -= 1
    cot_loi = so_cot + 1
    wb = Workbook()
    ws = wb.active
    ws.title = (du_lieu["ten_trang"] or "Mo ho so")[:31]
    hd = du_lieu["dong_tieu_de"]
    for j, v in enumerate(goc[:so_cot], start=1):
        ws.cell(row=hd, column=j, value=v).font = Font(bold=True)
    o = ws.cell(row=hd, column=cot_loi, value="Lỗi cần sửa (cột này được bỏ qua khi tải lên lại)")
    o.font, o.fill = Font(bold=True, color="9C0006"), vang
    cot_ngay = du_lieu["cot"].get("ngay_mo")
    for d in du_lieu["ds"]:
        r = d["_dong"]
        for j, v in enumerate(d["_goc"][:so_cot], start=1):
            o = ws.cell(row=r, column=j, value=v)
            if j - 1 == cot_ngay and hasattr(v, "year"):
                o.number_format = "dd/mm/yyyy"
        ds_loi = theo_dong.get(r, [])
        if not ds_loi:
            continue
        for x in ds_loi:
            if x.cot:
                o = ws.cell(row=r, column=column_index_from_string(x.cot))
                o.fill = do
                o.comment = Comment(f"{x.loi}. {x.cach_sua}".strip(), "Kho HSTL")
        o = ws.cell(row=r, column=cot_loi, value="; ".join(
            (f"Cột {x.cot} ({x.ten_cot}): " if x.cot else "") + f"{x.loi}. {x.cach_sua}".strip() for x in ds_loi))
        o.fill, o.alignment = vang, Alignment(wrap_text=True, vertical="top")
    for j in range(1, so_cot + 1):
        ws.column_dimensions[get_column_letter(j)].width = 40 if j - 1 == du_lieu["cot"].get("tieu_de") else 16
    ws.column_dimensions[get_column_letter(cot_loi)].width = 70
    ws.freeze_panes = ws.cell(row=hd + 1, column=1)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()
