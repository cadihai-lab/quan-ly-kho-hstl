"""Xếp hồ sơ lên kệ bằng câu nói hoặc câu gõ, ví dụ "xếp hồ sơ năm 2010 số 123 lên dãy 1 kệ 2 tầng 3".

Hai bước (người dùng chọn 05/12/2026): trợ lý hiểu câu, kiểm tra trước rồi nhắc lại mã hồ sơ và nơi đặt nghe được
kèm nút Xác nhận; chỉ khi bấm Xác nhận mới lưu. Nút mang một mã ký (django.core.signing) gắn với người dùng, hồ sơ
và nơi đến, hết hạn sau 5 phút. Việc lưu đi qua dịch vụ kho có sẵn (doi_noi_dat cho hồ sơ đang trong kho;
xep_ho_so_du_lieu_cu cho hồ sơ dữ liệu cũ chưa có vị trí), nên có cùng điều kiện và cùng nhật ký với thao tác
trên trang. Hồ sơ nộp lưu trên hệ thống chưa vào kho vẫn phải nhập kho qua đợt (biên bản giao nhận).
"""
import re
from urllib.parse import urlencode

from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.urls import reverse

from apps.ho_so.models import HoSo
from apps.kho.models import Hop, ViTri
from apps.tai_khoan.phan_quyen import co_quyen

from .nhan_dang import co, tim_kho

HS = HoSo.TrangThai
QUYEN_KHO = "kho.nhap_kho"
QUYEN_DU_LIEU_CU = "ho_so.nhap_du_lieu_cu"
MUOI = "tro_ly.xep"
HAN_GIAY = 300
LY_DO = "Xếp qua Trợ lý lưu trữ (người dùng xác nhận)"
TU_XEP = ("xep", "dat", "de", "dua", "chuyen", "cat", "nhap vi tri", "ghi vi tri")
TOI_DA_CHON = 6

# Số đọc một chữ đứng sau "dãy/kệ/tầng/số/hộp" (nhan_dang.so_tu_chu giữ nguyên số một chữ đứng riêng).
_MOT_CHU = {"khong": 0, "mot": 1, "hai": 2, "ba": 3, "bon": 4, "tu": 4, "nam": 5, "sau": 6, "bay": 7, "tam": 8,
            "chin": 9, "muoi": 10}
_SAU_TU = re.compile(r" (day|ke|tang|so|hop) (" + "|".join(_MOT_CHU) + r")(?= )")
_DAY = re.compile(r" day (\d{1,3}) ")
_KE = re.compile(r" ke (\d{1,3}) ")
_TANG = re.compile(r" tang (?:ke )?(\d{1,3}) ")
_NAM_SO = re.compile(r"(?:nam )?((?:19|20)\d\d) (?:so|stt|thu tu) (\d{1,5}) |(?:so|stt) (\d{1,5}) nam ((?:19|20)\d\d) ")
# Loại hồ sơ nói kèm -> đoạn mã (quy tắc mã kho Vĩnh Hiệp: VH-KTNQ-CTKT-<năm>-<STT>, -NK-, -KHAC-...).
_LOAI_MA = (("chung tu ke toan", "-CTKT-"), ("ke toan", "-CTKT-"), ("nha khach", "-NK-"), ("tap khac", "-KHAC-"))


class _ThuTruoc(Exception):
    """Dùng để quay lui giao dịch sau khi kiểm tra thử."""


def _kq(dong, ds=None, nut=None, loai="xep"):
    return {"loai": loai, "dong": dong, "ds": ds or [], "nut": nut or [], "goi_y": []}


def _chuan_so(t):
    return _SAU_TU.sub(lambda m: f" {m.group(1)} {_MOT_CHU[m.group(2)]}", t)


def la_cau_xep(t):
    """Câu có động từ xếp/đặt và có nơi đến dạng dãy-kệ-tầng hoặc mã (mã kiểm tra sau với dữ liệu)."""
    t = _chuan_so(t)
    return co(t, *TU_XEP) and (bool(_TANG.search(t)) or co(t, "len", "vao", "o", "toi", "sang", "tai"))


def tim_ho_so_noi(user, ch, qs):
    """Hồ sơ người dùng nhắc tới: theo mã gõ/nói đủ, hoặc "năm 2010 số 123" (đuôi mã). Trả về (danh sách, mã đã dùng)."""
    for ma in ch.ma:
        h = qs.filter(ma__iexact=ma).first()
        if h is not None:
            return [h], {ma}
    t = _chuan_so(ch.t)
    m = _NAM_SO.search(t)
    if not m:
        return [], set()
    nam, so = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
    ds = qs.filter(ma__iregex=rf"-{nam}-0*{int(so)}B?$")
    for cum, doan in _LOAI_MA:
        if co(t, cum):
            ds = ds.filter(ma__icontains=doan)
            break
    return list(ds.select_related("don_vi").order_by("ma")[:TOI_DA_CHON + 1]), set()


def _noi_dat_cho_phep(user):
    from apps.ho_so.views import noi_dat_cho_phep

    return noi_dat_cho_phep(user)


def _tim_noi_den(user, ch, bo_ma):
    """Trả về (danh sách nơi đến khớp, thông báo lỗi). Nơi đến là Hop hoặc ViTri tầng kệ trong kho được nhập."""
    from apps.kho.dich_vu import tim_noi_dat, vi_tri_trong_pham_vi

    ds_hop, ds_tang = _noi_dat_cho_phep(user)
    for ma in ch.ma:
        if ma in bo_ma:
            continue
        try:
            noi = tim_noi_dat(ma, ds_hop, ds_tang)
        except ValidationError:
            continue
        if noi is not None:
            return [noi], ""
    t = _chuan_so(ch.t)
    d, k, g = _DAY.search(t), _KE.search(t), _TANG.search(t)
    if not g:
        return [], ""
    if not (d and k):
        return [], "Anh/chị nói đủ dãy, kệ và tầng giúp, ví dụ \"dãy 1 kệ 2 tầng 3\"."
    mau = rf"-D0*{int(d.group(1))}-K0*{int(k.group(1))}-T0*{int(g.group(1))}$"
    qs = ds_tang.filter(ma__iregex=mau)
    kho = tim_kho(ch, vi_tri_trong_pham_vi(user, QUYEN_KHO).filter(vi_tri_cha__isnull=True))
    if kho is not None:
        qs = qs.filter(ma__istartswith=f"{kho.ma}-")
    ds = list(qs.order_by("ma")[:TOI_DA_CHON])
    if not ds:
        noi = f"dãy {d.group(1)} kệ {k.group(1)} tầng {g.group(1)}" + (f" ở {kho.ten}" if kho else "")
        return [], f"Không thấy tầng kệ {noi} trong kho anh/chị được nhập."
    return ds, ""


def _ten_noi(noi):
    if isinstance(noi, Hop):
        return f"{noi.get_loai_display()} số {noi.ma} · {noi.vi_tri.ma}"
    return f"Để rời · {noi.ma}" + (f" ({noi.ten})" if noi.ten else "")


def _dong_hs(h):
    return {"nhan": f"{h.ma}: {h.tieu_de[:80]}", "phu": h.noi_dat or h.get_trang_thai_display(),
            "url": reverse("ho_so_chi_tiet", args=[h.pk])}


def _thuc_hien(user, h, noi):
    """Lưu thật (trong giao dịch của nơi gọi). Ném ValidationError nếu không được."""
    from apps.kho import dich_vu as kho
    from apps.kho.dich_vu import vi_tri_trong_pham_vi

    if not co_quyen(user, QUYEN_KHO):
        raise ValidationError("Anh/chị chưa có quyền nhập kho nên chưa xếp hồ sơ được.")
    ds_hop, ds_tang = _noi_dat_cho_phep(user)
    if isinstance(noi, Hop):
        if not ds_hop.filter(pk=noi.pk).exists():
            raise ValidationError("Hộp/cặp/bìa này không thuộc kho anh/chị được nhập.")
    elif not ds_tang.filter(pk=noi.pk).exists():
        raise ValidationError("Tầng kệ này không thuộc kho anh/chị được nhập.")
    if h.trang_thai in (HS.TRONG_KHO, HS.CHO_HUY):
        hien_tai = h.vi_tri_thuc
        if hien_tai is None or not vi_tri_trong_pham_vi(user, QUYEN_KHO).filter(pk=hien_tai.pk).exists():
            raise ValidationError("Hồ sơ không nằm trong kho anh/chị quản lý.")
        return kho.doi_noi_dat(h, noi, LY_DO, user)
    if h.trang_thai == HS.DA_NOP_LUU and h.nguon == HoSo.Nguon.DU_LIEU_CU:
        if not co_quyen(user, QUYEN_DU_LIEU_CU):
            raise ValidationError("Xếp hồ sơ dữ liệu cũ chưa vào kho cần thêm quyền nhập dữ liệu cũ.")
        return kho.xep_ho_so_du_lieu_cu(h, noi, LY_DO, user)
    if h.trang_thai == HS.DA_NOP_LUU:
        raise ValidationError("Hồ sơ này nộp lưu trên hệ thống, phải nhập kho qua đợt nhập kho (biên bản giao "
                              "nhận), không xếp trực tiếp được.")
    raise ValidationError(f"Hồ sơ đang ở trạng thái \"{h.get_trang_thai_display()}\", không xếp lên kệ được.")


def _thu(user, h, noi):
    """Chạy thử _thuc_hien rồi quay lui, để báo lỗi ngay trước khi hỏi xác nhận."""
    try:
        with transaction.atomic():
            _thuc_hien(user, h, noi)
            raise _ThuTruoc
    except _ThuTruoc:
        return ""
    except ValidationError as e:
        return " ".join(e.messages)


def tra_loi_xep(user, ch):
    """Hiểu câu xếp hồ sơ. Trả về câu trả lời, hoặc None nếu không phải câu xếp (để trợ lý xử lý tiếp)."""
    from apps.ho_so.views import ho_so_trong_pham_vi

    if not la_cau_xep(ch.t):
        return None
    qs = ho_so_trong_pham_vi(user).select_related("hop__vi_tri", "vi_tri", "don_vi")
    ds_hs, ma_hs = tim_ho_so_noi(user, ch, qs)
    ds_noi, loi_noi = _tim_noi_den(user, ch, ma_hs)
    if not ds_noi and not loi_noi:
        return None  # không có nơi đến: có thể là câu hỏi "hồ sơ X để ở đâu"
    if not co_quyen(user, QUYEN_KHO):
        return _kq(["Anh/chị chưa có quyền nhập kho nên trợ lý chưa xếp hồ sơ giúp được."])
    if loi_noi:
        return _kq([loi_noi])
    if not ds_hs and not co(ch.t, "xep", "chuyen", "dua", "cat"):
        return None  # "hồ sơ đặt ở tầng X có bao nhiêu": câu hỏi, không phải lệnh xếp
    if not ds_hs:
        return _kq(["Trợ lý chưa nghe ra hồ sơ nào. Anh/chị nói mã hồ sơ, hoặc năm và số thứ tự, ví dụ "
                    "\"xếp chứng từ kế toán năm 2010 số 123 lên dãy 1 kệ 2 tầng 3\"."])
    noi_txt = ds_noi[0].ma
    if len(ds_hs) > 1:
        ds = [dict(_dong_hs(h), url="#hoi:" + f"xếp hồ sơ {h.ma} lên {noi_txt}") for h in ds_hs[:TOI_DA_CHON]]
        return _kq(["Có nhiều hồ sơ khớp. Anh/chị chọn đúng hồ sơ:"], ds=ds)
    h = ds_hs[0]
    if len(ds_noi) > 1:
        ds = [{"nhan": _ten_noi(n), "phu": "", "url": "#hoi:" + f"xếp hồ sơ {h.ma} lên {n.ma}"} for n in ds_noi]
        return _kq(["Có tầng kệ trùng số ở nhiều kho. Anh/chị chọn đúng nơi:"], ds=ds)
    noi = ds_noi[0]
    if (loi := _thu(user, h, noi)):
        return _kq([f"Chưa xếp được hồ sơ **{h.ma}**: {loi}"], nut=[{"nhan": "Mở hồ sơ", "url": reverse(
            "ho_so_chi_tiet", args=[h.pk])}])
    ma = signing.dumps({"u": user.pk, "h": h.pk, "k": "hop" if isinstance(noi, Hop) else "vt", "n": noi.pk},
                       salt=MUOI)
    return _kq([f"Xếp hồ sơ **{h.ma}**: {h.tieu_de[:90]}",
                f"Đang ở: {h.noi_dat or 'chưa có nơi đặt'}.",
                f"Xếp lên: **{_ten_noi(noi)}**.",
                "Anh/chị kiểm tra đúng chưa rồi bấm Xác nhận. Nghe sai thì nói lại."],
               nut=[{"nhan": "Xác nhận", "xac_nhan": ma}, {"nhan": "Mở hồ sơ", "url": reverse(
                   "ho_so_chi_tiet", args=[h.pk])}], loai="xac_nhan")


def xac_nhan(user, ma):
    """Lưu sau khi người dùng bấm Xác nhận. Trả về câu trả lời cho khung chat."""
    from apps.ho_so.views import ho_so_trong_pham_vi

    try:
        d = signing.loads(ma, salt=MUOI, max_age=HAN_GIAY)
    except signing.SignatureExpired:
        return _kq(["Yêu cầu xác nhận đã quá 5 phút. Anh/chị nói lại câu xếp hồ sơ."], loai="loi")
    except signing.BadSignature:
        return _kq(["Mã xác nhận không hợp lệ."], loai="loi")
    if d.get("u") != user.pk:
        return _kq(["Mã xác nhận không phải của anh/chị."], loai="loi")
    h = ho_so_trong_pham_vi(user).select_related("hop__vi_tri", "vi_tri").filter(pk=d.get("h")).first()
    noi = (Hop if d.get("k") == "hop" else ViTri).objects.filter(pk=d.get("n")).first()
    if h is None or noi is None:
        return _kq(["Không tìm thấy hồ sơ hoặc nơi đặt nữa."], loai="loi")
    try:
        with transaction.atomic():
            h = _thuc_hien(user, h, noi)
    except ValidationError as e:
        return _kq([f"Chưa lưu: {' '.join(e.messages)}"], loai="loi")
    nut = [{"nhan": "Mở hồ sơ", "url": reverse("ho_so_chi_tiet", args=[h.pk])}]
    if co_quyen(user, "kho.xem"):
        nut.append({"nhan": "Xem trên sơ đồ kho", "url": f"{reverse('kho_ds')}?{urlencode({'tim': h.ma})}"})
    return _kq([f"Đã xếp hồ sơ **{h.ma}**. Nơi đặt mới: {h.noi_dat}.", "Đã ghi nhật ký hệ thống."], nut=nut, loai="da_xep")
