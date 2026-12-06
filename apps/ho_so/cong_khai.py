"""Phòng lập hồ sơ (M01 bìa, M02 mục lục văn bản, M03 chứng từ kết thúc) KHÔNG cần tài khoản, chỉ mạng nội bộ.

1. /mau-ho-so/: điền và in nhanh, KHÔNG lưu gì (dùng khi chưa có danh mục hiệu lực hoặc chỉ cần bản in).
2. /lap-ho-so/: mở hồ sơ và LƯU trên hệ thống không đăng nhập (người dùng chọn 05/12/2026). Người mở tự khai họ tên,
   SĐT; hệ thống ghi IP, giới hạn số hồ sơ mỗi máy mỗi giờ. Sửa tiếp qua đường dẫn bí mật (chỉ lưu băm của mã).
   Đưa hồ sơ vào đợt nộp lưu vẫn cần tài khoản có quyền lập hồ sơ của đơn vị.
"""
import hashlib
import secrets
from datetime import date, timedelta
from types import SimpleNamespace

import segno
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_http_methods

from apps.khai_thac.cong_khai import _chi_noi_bo
from apps.nhat_ky.models import NhatKyHeThong
from apps.nhat_ky.middleware import lay_ip
from apps.to_chuc.models import DonVi

from . import dich_vu, lap_ho_so
from .doc_so import doc_so
from .forms import MoHoSoCongKhaiForm
from .lap_ho_so import ten_don_vi_tren_bia
from .models import HoSo, LapKhongDangNhap

TOI_DA_VAN_BAN = 300


def _chu(post, ten, dai=300):
    return (post.get(ten) or "").strip()[:dai]


def _ngay(gia_tri):
    try:
        return date.fromisoformat((gia_tri or "").strip()[:10])
    except ValueError:
        return None


def _so(gia_tri):
    g = (gia_tri or "").strip()
    return int(g) if g.isdigit() and len(g) <= 7 else None


@_chi_noi_bo
@require_http_methods(["GET", "POST"])
def mau_ho_so(request):
    ds_don_vi = DonVi.objects.filter(con_hieu_luc=True).order_by("thu_tu", "ten")
    if request.method == "GET":
        return render(request, "ho_so/cong_khai_mau.html", {"ds_don_vi": ds_don_vi})
    p = request.POST
    mau = p.get("mau")
    if mau not in ("m01", "m02", "m03"):
        raise Http404
    dv = ds_don_vi.filter(pk=_so(p.get("don_vi")) or 0).select_related("don_vi_cha").first()
    ten_dv = ten_don_vi_tren_bia(dv) if dv else [x for x in [_chu(p, "ten_don_vi")] if x]
    hs = SimpleNamespace(
        ma=_chu(p, "ma", 60), tieu_de=_chu(p, "tieu_de", 2000), ngay_mo=_ngay(p.get("ngay_mo")),
        thoi_gian_bat_dau=_chu(p, "thoi_gian_bat_dau", 10), thoi_gian_ket_thuc=_chu(p, "thoi_gian_ket_thuc", 10),
        so_to_trang=_so(p.get("so_to")), thoi_han_hien_thi=_chu(p, "thoi_han"), so_tap_hien_thi="",
        phong=None, so_quan_ly=None, ho_so_so=None)
    ct = SimpleNamespace(tu_so=_chu(p, "tu_so", 20), den_so=_chu(p, "den_so", 20), so_trung=_chu(p, "so_trung", 500),
                         so_khuyet=_chu(p, "so_khuyet", 500), dac_diem=_chu(p, "dac_diem", 2000),
                         phan_bo_sung=_chu(p, "phan_bo_sung", 2000), ngay_lap=_ngay(p.get("ngay_lap")))
    cot = ["stt", "so_ky_hieu", "ngay", "trich_yeu", "tac_gia", "to_so", "ghi_chu"]
    hang = zip(*[p.getlist("vb_" + c)[:TOI_DA_VAN_BAN] for c in cot])
    ds = []
    for h in hang:
        d = dict(zip(cot, (x.strip()[:1000] for x in h)))
        if not any(d.values()):
            continue
        d["ngay"] = _ngay(d["ngay"])
        ds.append(SimpleNamespace(**d))
    qr = None
    if mau == "m01" and hs.ma:
        qr = mark_safe(segno.make_qr(hs.ma, error="m").svg_inline(omitsize=True, border=2))
    return render(request, f"ho_so/in_{mau}.html", {
        "hs": hs, "ct": ct, "ds": ds, "qr": qr, "ten_dv": ten_dv, "cong_khai": True,
        "so_to_chu": doc_so(hs.so_to_trang) if hs.so_to_trang else ""})


# ---------------- Lập hồ sơ và LƯU không cần đăng nhập (người dùng chọn 05/12/2026) ----------------

KHOA_LAP_KHONG_DANG_NHAP = 734_201_017


def _bam(ma):
    return hashlib.sha256(ma.encode()).hexdigest()


def _lay_theo_ma(ma):
    lk = get_object_or_404(LapKhongDangNhap.objects.select_related(
        "ho_so__don_vi__don_vi_cha", "ho_so__dot_nop_luu", "ho_so__loai_ho_so"), ma_sua_bam=_bam(ma))
    return lk.ho_so


def _sua_duoc(hs):
    return hs.trang_thai == HoSo.TrangThai.NHAP and (hs.dot_nop_luu_id is None or hs.dot_nop_luu.sua_duoc)


def _urls(ma):
    goc = reverse("lap_cong_khai", args=[ma])
    return {"lap": goc, "ket_thuc": goc + "ket-thuc/", "bo_goc": goc + "van-ban/", "thao_tac": goc + "viec/",
            "in": {m: goc + f"in/{m}/" for m in ("m01", "m02", "m03")}}


@_chi_noi_bo
def mo_cong_khai(request):
    form = MoHoSoCongKhaiForm(request.POST or None, initial={"ngay_mo": timezone.localdate()})
    if request.method == "POST" and form.is_valid():
        ip = lay_ip(request)
        hs = form.save(commit=False)
        hs.trang_thai, hs.nguoi_tao = HoSo.TrangThai.NHAP, None
        ma = secrets.token_urlsafe(24)
        try:
            with transaction.atomic():
                with connection.cursor() as c:
                    c.execute("SELECT pg_advisory_xact_lock(%s)", [KHOA_LAP_KHONG_DANG_NHAP])
                da_mo = LapKhongDangNhap.objects.filter(ip_tao=ip,
                                                        thoi_diem__gte=timezone.now() - timedelta(hours=1)).count()
                if da_mo >= settings.LAP_HO_SO_KHONG_DANG_NHAP_MOI_GIO:
                    raise ValidationError(f"Máy này đã mở {da_mo} hồ sơ trong 1 giờ qua. Vui lòng thử lại sau.")
                dich_vu.chuan_bi_ho_so_moi(hs)
                hs.full_clean(exclude=["nguoi_tao"])
                hs.save()
                LapKhongDangNhap.objects.create(ho_so=hs, ho_ten=form.cleaned_data["ho_ten"].strip(),
                                                chuc_vu=form.cleaned_data["chuc_vu"].strip(),
                                                so_dien_thoai=form.cleaned_data["so_dien_thoai"].strip(),
                                                ip_tao=ip, ma_sua_bam=_bam(ma))
        except ValidationError as e:
            for k, v in getattr(e, "message_dict", {None: e.messages}).items():
                form.add_error(k if k in form.fields else None, v)
        else:
            lap_ho_so._nk(request, NhatKyHeThong.HanhDong.TAO, hs,
                          f"Mở hồ sơ không đăng nhập (M01): {hs.tieu_de[:200]}; người mở "
                          f"{form.cleaned_data['ho_ten']}, SĐT {form.cleaned_data['so_dien_thoai']}")
            messages.success(request, "Đã mở hồ sơ. Lưu lại đường dẫn trang này để nhập tiếp.")
            return redirect("lap_cong_khai", ma=ma)
    return render(request, "ho_so/cong_khai_mo.html", {"form": form})


@_chi_noi_bo
def lap_cong_khai(request, ma):
    hs = _lay_theo_ma(ma)
    return lap_ho_so.trang_lap(request, hs, _sua_duoc(hs), _urls(ma), them={"cong_khai": True})


@_chi_noi_bo
@require_http_methods(["POST"])
def thao_tac_cong_khai(request, ma, viec):
    hs = _lay_theo_ma(ma)
    return lap_ho_so.thao_tac_lap(request, hs, viec, reverse("lap_cong_khai", args=[ma]), reverse("trang_chu"))


@_chi_noi_bo
@require_http_methods(["POST"])
def bo_van_ban_cong_khai(request, ma, vb):
    hs = _lay_theo_ma(ma)
    if not _sua_duoc(hs):
        raise Http404
    return lap_ho_so.bo_van_ban(request, hs, vb, _urls(ma)["lap"])


@_chi_noi_bo
def ket_thuc_cong_khai(request, ma):
    hs = _lay_theo_ma(ma)
    if not _sua_duoc(hs):
        raise Http404
    return lap_ho_so.trang_ket_thuc(request, hs, _urls(ma)["lap"])


@_chi_noi_bo
def in_cong_khai(request, ma, mau):
    return lap_ho_so.trang_in(request, _lay_theo_ma(ma), mau)
