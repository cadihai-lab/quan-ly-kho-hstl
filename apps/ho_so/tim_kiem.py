"""Tìm hồ sơ theo từ khóa: mã, tiêu đề, ghi chú, mục lục văn bản (M02), ngày, cụm từ, mã phòng / vị trí / hộp.

Yêu cầu của chi nhánh (11/12/2026): tra thông tin khách hàng qua tiêu đề hồ sơ và mục lục văn bản; tìm phải dễ và
chính xác nhất. Quy tắc:
- Gõ có dấu hay không dấu đều được. Mỗi từ khớp theo ĐẦU TỪ: "anh" khớp "Anh", "Ánh" nhưng không khớp "Khánh";
  "nguy" vẫn khớp "Nguyễn". Gõ nhiều từ thì hồ sơ phải có đủ các từ (mỗi từ có thể nằm ở hồ sơ hoặc ở một văn bản
  trong mục lục của hồ sơ).
- "cụm từ" trong ngoặc kép: phải có nguyên cụm, đúng thứ tự, bắt đầu ở đầu một từ. Cụm trong ngoặc không được hiểu
  thành mã phòng hay vị trí.
- Ngày 15/03/2012 (hoặc 15-03-2012, 15.03.2012), tháng 03/2012, năm 2012: khớp hồ sơ có khoảng thời gian bắt đầu -
  kết thúc giao với ngày/tháng/năm đó, văn bản có ngày trong đó, hoặc chữ đó trong hồ sơ.
- Mã phòng (KTNQ, CR-KTNQ…), mã vị trí kho (HR-D03, VH-D01-K05-T06…) và số hộp/cặp/bìa gõ trong ô tìm được hiểu thành
  bộ lọc (hiện thành nhãn trên trang để bỏ đi được), không so như chữ.
- Kết quả xếp theo điểm: đúng mã hồ sơ > nguyên cụm trong mã/tiêu đề > đủ từ trong mã/tiêu đề > đủ từ trong hồ sơ
  (kể cả ghi chú, khoảng thời gian) > chỉ khớp nhờ mục lục văn bản; cùng điểm thì năm kết thúc mới hơn trước.
- Trang tra cứu không đăng nhập chỉ tìm trên mã và tiêu đề (apps.khai_thac.cong_khai).

Chỉ dùng biểu thức chính quy có sẵn của PostgreSQL trên cột đã bỏ dấu, không cần tiện ích mở rộng.
"""
import calendar
import datetime
import re
import unicodedata
from dataclasses import dataclass, field

from django.db.models import Case, Count, Exists, F, IntegerField, OuterRef, Q, Value, When
from django.utils.html import escape
from django.utils.safestring import mark_safe

_CUM_TU = re.compile(r'"([^"]*)"|“([^”]*)”|(\S+)')
_NGAY = re.compile(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$")
_THANG = re.compile(r"^(\d{1,2})[/.-](\d{4})$")
_NAM = re.compile(r"^(19[5-9]\d|20\d\d)$")
_CO_THE_LA_MA = re.compile(r"^[a-z0-9][a-z0-9.-]*[a-z0-9]$")
TOI_DA_TU = 12


def khong_dau(s):
    from apps.danh_muc.dich_vu import _khong_dau

    return _khong_dau(s)


def khoang_cua(chu):
    """'15/03/2012' -> (ngày, ngày); '03/2012' -> (đầu tháng, cuối tháng); '2012' -> (01/01, 31/12). Sai -> None."""
    from .models import MAU_THOI_GIAN

    m = MAU_THOI_GIAN.match((chu or "").strip())
    if not m:
        return None
    a, b, nam = m.groups()
    try:
        nam = int(nam)
        if b is not None:
            d = datetime.date(nam, int(b), int(a))
            return d, d
        if a is not None:
            thang = int(a)
            return datetime.date(nam, thang, 1), datetime.date(nam, thang, calendar.monthrange(nam, thang)[1])
        return datetime.date(nam, 1, 1), datetime.date(nam, 12, 31)
    except ValueError:
        return None


def _ngay_cua_tu(tu):
    """Từ khóa dạng ngày, tháng hoặc năm -> (từ đầu, đến cuối); không phải -> None."""
    if m := _NGAY.match(tu):
        return khoang_cua(f"{m.group(1)}/{m.group(2)}/{m.group(3)}")
    if m := _THANG.match(tu):
        return khoang_cua(f"{m.group(1)}/{m.group(2)}")
    if _NAM.match(tu):
        return khoang_cua(tu)
    return None


@dataclass
class TuKhoa:
    goc: str  # đúng như người dùng gõ (để bỏ nhãn)
    chu: str  # bỏ dấu, chữ thường
    ngay: tuple | None = None
    cum: bool = False  # trong ngoặc kép
    loai: str = "CHU"  # CHU, DON_VI, VI_TRI, HOP
    doi_tuong: object = None

    @property
    def nhan(self):
        """Nhãn hiện trên trang: cách hệ thống đã hiểu từ khóa này."""
        if self.loai == "DON_VI":
            return f"Đơn vị: {self.doi_tuong.ten}"
        if self.loai == "VI_TRI":
            return f"Vị trí: {self.doi_tuong.ma}"
        if self.loai == "HOP":
            return f"Hộp/cặp/bìa số {self.doi_tuong.ma}"
        if self.ngay is not None:
            bd, kt = self.ngay
            if bd == kt:
                return f"Ngày {bd:%d/%m/%Y}"
            return f"Năm {bd.year}" if (bd.month, bd.day, kt.month, kt.day) == (1, 1, 12, 31) else f"Tháng {bd:%m/%Y}"
        return f"Cụm “{self.goc}”" if self.cum else ""


@dataclass
class PhanTich:
    tu: list = field(default_factory=list)

    @property
    def chu(self):
        """Các từ khóa so như chữ (kể cả ngày, năm)."""
        return [t for t in self.tu if t.loai == "CHU"]

    @property
    def cac_chu(self):
        return [t.chu for t in self.chu]

    def nhan(self):
        """[(nhãn, chuỗi tìm khi bỏ nhãn này)] cho các từ khóa được hiểu đặc biệt."""
        ra = []
        for i, t in enumerate(self.tu):
            if t.nhan:
                con_lai = [(f'"{x.goc}"' if x.cum else x.goc) for j, x in enumerate(self.tu) if j != i]
                ra.append((t.nhan, " ".join(con_lai)))
        return ra


def phan_tich(q, hieu_ma=True):
    """Tách chuỗi tìm thành từ khóa. hieu_ma=False: không tra mã phòng / vị trí / hộp (trang không đăng nhập)."""
    from apps.kho.models import Hop, ViTri
    from apps.to_chuc.models import DonVi

    kq = PhanTich()
    for m in _CUM_TU.finditer(q or ""):
        cum = m.group(3) is None
        goc = next(g for g in m.groups() if g is not None).strip()
        chu = " ".join(khong_dau(goc).split())
        if not chu:
            continue
        t = TuKhoa(goc=goc, chu=chu, cum=cum)
        if not cum:
            t.ngay = _ngay_cua_tu(chu)
            if t.ngay is not None and not _NAM.match(chu):
                # Chữ trong tiêu đề luôn ghi dạng 15/03/2012: đổi 15-03-2012 hay 15.3.2012 về dạng đó để so chữ.
                t.chu = f"{t.ngay[0]:%d/%m/%Y}" if t.ngay[0] == t.ngay[1] else f"{t.ngay[0]:%m/%Y}"
            elif hieu_ma and t.ngay is None and _CO_THE_LA_MA.match(chu) and not chu.isdigit():
                for loai, model in (("DON_VI", DonVi), ("VI_TRI", ViTri), ("HOP", Hop)):
                    if (o := model.objects.filter(ma__iexact=chu).first()) is not None:
                        t.loai, t.doi_tuong = loai, o
                        break
        kq.tu.append(t)
        if len(kq.tu) >= TOI_DA_TU:
            break
    return kq


def tach_tu_khoa(q):
    """[(chữ bỏ dấu, khoảng ngày hoặc None)] của các từ khóa so như chữ."""
    return [(t.chu, t.ngay) for t in phan_tich(q).chu]


def mau_dau_tu(chu):
    r"""Biểu thức chính quy PostgreSQL: `chu` bắt đầu ở đầu một từ (\m), các ký tự đặc biệt được thoát."""
    thoat = re.sub(r"([.^$*+?()\[\]{}|\\])", r"\\\1", chu)
    return (r"\m" + thoat) if re.match(r"\w", chu) else thoat


def _q_chu(cot, chu):
    return Q(**{f"{cot}__regex": mau_dau_tu(chu)})


def _q_ngay(ngay):
    bd, kt = ngay
    return Q(ngay_bat_dau_tim__isnull=False, ngay_bat_dau_tim__lte=kt, ngay_ket_thuc_tim__gte=bd)


def _dk_van_ban(t):
    from .models import VanBanHoSo

    dk = _q_chu("tim_kiem", t.chu)
    if t.ngay is not None:
        dk |= Q(ngay__range=t.ngay)
    return VanBanHoSo.objects.filter(dk, ho_so=OuterRef("pk"))


def dieu_kien(t):
    """Điều kiện Q cho một từ khóa (so như chữ) trên hồ sơ, kể cả mục lục văn bản của hồ sơ."""
    dk = _q_chu("tim_kiem", t.chu) | Q(loai_ho_so__ma__iexact=t.chu) | Exists(_dk_van_ban(t))
    if t.chu.isdigit() and len(t.chu) < 9 and not _NAM.match(t.chu):
        dk |= Q(ho_so_so=int(t.chu))
    if t.ngay is not None:
        dk |= _q_ngay(t.ngay)
    return dk


def dieu_kien_loc(t):
    if t.loai == "DON_VI":
        return Q(don_vi=t.doi_tuong)
    if t.loai == "HOP":
        return Q(hop=t.doi_tuong)
    ids = t.doi_tuong.ds_id_hau_due() | {t.doi_tuong.pk}
    return Q(hop__vi_tri_id__in=ids) | Q(vi_tri_id__in=ids)


def loc(qs, q):
    """Lọc hồ sơ theo chuỗi tìm kiếm. Trả về (queryset, PhanTich)."""
    pt = phan_tich(q)
    for t in pt.tu:
        qs = qs.filter(dieu_kien(t) if t.loai == "CHU" else dieu_kien_loc(t))
    return qs, pt


def _diem(dk, gia_tri):
    return Case(When(dk, then=Value(gia_tri)), default=Value(0), output_field=IntegerField())


def xep_hang(qs, pt, q=""):
    """Xếp theo điểm (xem đầu tệp), cùng điểm thì năm kết thúc mới hơn trước. Không có từ khóa: giữ thứ tự cũ."""
    chu = pt.chu
    ma = (q or "").strip()
    if not chu and not ma:
        return qs
    tong = _diem(Q(ma__iexact=ma), 1000) if ma and " " not in ma else Value(0, output_field=IntegerField())
    if chu:
        tieu_de, ho_so = Q(), Q()
        for t in chu:
            tieu_de &= _q_chu("tim_kiem_cong_khai", t.chu)
            con = _q_chu("tim_kiem", t.chu)
            if t.ngay is not None:
                con |= _q_ngay(t.ngay)
            ho_so &= con
        tong = tong + _diem(_q_chu("tim_kiem_cong_khai", " ".join(pt.cac_chu)), 300) + _diem(tieu_de, 200) \
            + _diem(ho_so, 100)
    return qs.annotate(_diem=tong).order_by("-_diem", F("nam_ket_thuc").desc(nulls_last=True),
                                            *qs.model._meta.ordering)


def gan_van_ban_khop(ds_ho_so, tu_khoa, toi_da=3):
    """Gắn cho từng hồ sơ: h.van_ban_khop (tối đa `toi_da` dòng M02 khớp ít nhất một từ khóa), h.so_van_ban_khop và
    h.so_dong_muc_luc (tổng số dòng mục lục của hồ sơ, để ghi "dòng 3/12"). tu_khoa: PhanTich hoặc [(chữ, ngày)]."""
    from .models import VanBanHoSo

    if isinstance(tu_khoa, PhanTich):
        tu_khoa = [(t.chu, t.ngay) for t in tu_khoa.chu]
    ds_ho_so = list(ds_ho_so)
    for h in ds_ho_so:
        h.van_ban_khop, h.so_van_ban_khop, h.so_dong_muc_luc = [], 0, 0
    if not tu_khoa or not ds_ho_so:
        return ds_ho_so
    dk = Q()
    for chu, ngay in tu_khoa:
        dk |= _q_chu("tim_kiem", chu)
        if ngay is not None:
            dk |= Q(ngay__range=ngay)
    theo_id = {h.pk: h for h in ds_ho_so}
    tong = dict(VanBanHoSo.objects.filter(ho_so_id__in=theo_id).values("ho_so_id").annotate(n=Count("id"))
                .values_list("ho_so_id", "n"))
    for h in ds_ho_so:
        h.so_dong_muc_luc = tong.get(h.pk, 0)
    for vb in VanBanHoSo.objects.filter(dk, ho_so_id__in=theo_id).order_by("ho_so_id", "stt", "id"):
        h = theo_id[vb.ho_so_id]
        h.so_van_ban_khop += 1
        if len(h.van_ban_khop) < toi_da:
            h.van_ban_khop.append(vb)
    return ds_ho_so


# ---------------- Tô đậm từ khóa trong kết quả ----------------

def _bo_dau_tung_ky_tu(s):
    """Bỏ dấu từng ký tự, giữ nguyên độ dài (để vị trí khớp trên chuỗi bỏ dấu dùng được cho chuỗi gốc)."""
    ra = []
    for c in s:
        k = "".join(x for x in unicodedata.normalize("NFD", c) if unicodedata.category(x) != "Mn")
        k = k.replace("đ", "d").replace("Đ", "D").lower()
        ra.append(k if len(k) == 1 else c.lower()[:1] or c)
    return "".join(ra)


def to_dam(van_ban, cac_chu):
    """HTML của `van_ban` với các đoạn khớp đầu từ của `cac_chu` (đã bỏ dấu) bọc trong <mark>."""
    goc = unicodedata.normalize("NFC", str(van_ban or ""))
    if not goc or not cac_chu:
        return escape(goc)
    bo_dau = _bo_dau_tung_ky_tu(goc)
    vung = []
    for chu in cac_chu:
        if chu:
            mau = (r"(?<!\w)" if re.match(r"\w", chu) else "") + re.escape(chu)
            vung += [(m.start(), m.end()) for m in re.finditer(mau, bo_dau)]
    if not vung:
        return escape(goc)
    vung.sort()
    gop = [list(vung[0])]
    for a, b in vung[1:]:
        if a <= gop[-1][1]:
            gop[-1][1] = max(gop[-1][1], b)
        else:
            gop.append([a, b])
    ra, truoc = [], 0
    for a, b in gop:
        ra += [escape(goc[truoc:a]), "<mark>", escape(goc[a:b]), "</mark>"]
        truoc = b
    ra.append(escape(goc[truoc:]))
    return mark_safe("".join(ra))
