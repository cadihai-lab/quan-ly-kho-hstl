"""Sổ M09 (đăng ký ra vào kho, QT 2719 Điều 10) và M11 (bàn giao chìa khóa, Điều 9) nhập trên phần mềm.

Phụ lục mẫu biểu QT 2719: đơn vị có phần mềm đáp ứng yêu cầu quản lý được thay mẫu dạng "Sổ" bằng sổ nhập và theo dõi
trên phần mềm. Dòng sổ chỉ ghi thêm, không xóa; M09 được ghi bổ sung giờ ra một lần. Mọi thao tác ghi nhật ký.
Khi in sổ giấy để ký: đánh số trang và đóng dấu giáp lai (ghi chú của mẫu).

Duyệt/xác nhận trên hệ thống là XÁC NHẬN ĐIỆN TỬ (ai, lúc nào, máy nào, ghi nhật ký), KHÔNG phải chữ ký số. Bản in ghi
thông tin duyệt kèm QR mở trang đối chiếu (phải đăng nhập), và vẫn chừa chỗ ký tay.
"""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.utils.dateparse import parse_time
from django.views.decorators.http import require_POST
import segno

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.phan_quyen import co_quyen, yeu_cau_quyen

from apps.khai_thac.views import _ten_chi_nhanh

from .dich_vu import vi_tri_trong_pham_vi
from .forms import SoChiaKhoaForm, SoRaVaoForm
from .models import SoBanGiaoChiaKhoa, SoRaVaoKho, ViTri

XEM = "kho.xem"
GHI = "kho.nhap_kho"  # người quản lý kho
DUYET = "kho.duyet_ra_vao"  # lãnh đạo duyệt M09


def _ds_kho(user, quyen):
    return vi_tri_trong_pham_vi(user, quyen).filter(loai=ViTri.Loai.KHO).order_by("ma")


def _loc(request, qs):
    ds_kho = _ds_kho(request.user, XEM)
    qs = qs.filter(kho__in=ds_kho)
    kho = request.GET.get("kho", "")
    if kho.isdigit():
        qs = qs.filter(kho_id=int(kho))
    if request.GET.get("cho_duyet") == "1" and hasattr(qs.model, "trang_thai"):
        qs = qs.filter(trang_thai="CHO_DUYET")
    return qs, ds_kho, kho


def _ghi_nk(request, mo_ta, obj, sau=None, truoc=None):
    nhat_ky.ghi(NhatKyHeThong.HanhDong.TAO if truoc is None else NhatKyHeThong.HanhDong.SUA, nguoi_dung=request.user,
                dia_chi_ip=lay_ip(request), doi_tuong=f"kho.{type(obj).__name__}", doi_tuong_id=obj.pk, mo_ta=mo_ta,
                du_lieu_truoc=truoc, du_lieu_sau=sau)


def _so(request, model, form_cls, mau, tieu_de, mo_ta):
    qs, ds_kho, kho = _loc(request, model.objects.select_related("kho", "nguoi_ghi"))
    duoc_ghi = co_quyen(request.user, GHI)
    form = None
    if duoc_ghi:
        form = form_cls(request.POST or None, ds_kho=_ds_kho(request.user, GHI),
                        initial={"kho": kho} if kho else None)
        if request.method == "POST" and form.is_valid():
            o = form.save(commit=False)
            o.nguoi_ghi = request.user
            o.full_clean()
            o.save()
            _ghi_nk(request, f"Ghi {mau}: {mo_ta(o)}", o, sau={"dong": mo_ta(o)})
            messages.success(request, "Đã ghi vào sổ.")
            return redirect(request.get_full_path())
    in_so = request.GET.get("in") == "1"
    ds = list(qs[:2000]) if in_so else Paginator(qs.reverse(), 50).get_page(request.GET.get("trang"))
    if in_so:
        for o in ds:
            o.qr = mark_safe(segno.make_qr(request.build_absolute_uri(reverse("so_kho_xac_minh", args=[o.ma_xac_minh])),
                                           error="m").svg_inline(omitsize=True, border=2))
    return render(request, f"kho/so_{mau.lower()}{'_in' if in_so else ''}.html", {
        "trang": ds, "ds": ds, "form": form, "ds_kho": ds_kho, "kho": kho, "tieu_de": tieu_de, "mau": mau,
        "duoc_ghi": duoc_ghi, "duoc_duyet": co_quyen(request.user, DUYET), "ten_don_vi": _ten_chi_nhanh() if in_so else ""})


@yeu_cau_quyen(XEM)
def so_ra_vao(request):
    return _so(request, SoRaVaoKho, SoRaVaoForm, "M09", "Sổ đăng ký ra vào kho",
               lambda o: f"{o.kho.ma} {o.ngay:%d/%m/%Y} {o.gio_vao:%H:%M} {o.ho_ten}: {o.muc_dich}")


@yeu_cau_quyen(XEM)
def so_chia_khoa(request):
    return _so(request, SoBanGiaoChiaKhoa, SoChiaKhoaForm, "M11", "Sổ bàn giao chìa khóa",
               lambda o: f"{o.kho.ma} {o.thoi_gian:%d/%m/%Y %H:%M} {o.get_loai_display()}: {o.ly_do}")


def _tiep(request, mac_dinh):
    nxt = request.POST.get("tiep", "")
    return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else mac_dinh)


@require_POST
@yeu_cau_quyen(DUYET)
def so_ra_vao_duyet(request, pk):
    """Lãnh đạo duyệt hoặc từ chối một dòng M09. Người ghi sổ không tự duyệt dòng của mình."""
    tu_choi = request.POST.get("ket_qua") == "tu_choi"
    ly_do = (request.POST.get("ly_do") or "").strip()[:500]
    with transaction.atomic():
        o = get_object_or_404(SoRaVaoKho.objects.select_for_update().filter(kho__in=_ds_kho(request.user, DUYET)),
                              pk=pk)
        loi = None
        if o.trang_thai != SoRaVaoKho.TrangThai.CHO_DUYET:
            loi = "Dòng này đã được xử lý."
        elif o.nguoi_ghi_id == request.user.pk:
            loi = "Không tự duyệt dòng sổ do chính mình ghi."
        elif tu_choi and not ly_do:
            loi = "Từ chối phải ghi lý do."
        if loi:
            messages.error(request, loi)
            return _tiep(request, "so_ra_vao")
        u = request.user
        ten = ", ".join(x for x in [u.ho_ten or u.username, u.chuc_vu] if x)
        tt = SoRaVaoKho.TrangThai.TU_CHOI if tu_choi else SoRaVaoKho.TrangThai.DA_DUYET
        SoRaVaoKho.objects.filter(pk=o.pk).update(
            trang_thai=tt, nguoi_duyet=u, lanh_dao_duyet=ten[:300], thoi_diem_duyet=timezone.now(),
            ly_do_tu_choi=ly_do if tu_choi else "")
        viec = f"Từ chối ({ly_do})" if tu_choi else "Duyệt"
        _ghi_nk(request, f"{viec} M09 dòng {o.pk}: {o.ho_ten}", o, truoc={"trang_thai": o.trang_thai},
                sau={"trang_thai": tt, "nguoi_duyet": ten})
    messages.success(request, "Đã từ chối." if tu_choi else "Đã duyệt.")
    return _tiep(request, "so_ra_vao")


@require_POST
@yeu_cau_quyen(XEM)
def so_chia_khoa_xac_nhan(request, pk):
    """Bên nhận chìa khóa (tài khoản được chỉ định khi ghi sổ) xác nhận đã nhận."""
    with transaction.atomic():
        o = get_object_or_404(SoBanGiaoChiaKhoa.objects.select_for_update(), pk=pk, nguoi_nhan=request.user)
        if o.thoi_diem_xac_nhan:
            messages.error(request, "Đã xác nhận trước đó.")
            return _tiep(request, "so_chia_khoa")
        SoBanGiaoChiaKhoa.objects.filter(pk=o.pk).update(thoi_diem_xac_nhan=timezone.now())
        _ghi_nk(request, f"Bên nhận xác nhận M11 dòng {o.pk}", o, truoc={"xac_nhan": None}, sau={"xac_nhan": True})
    messages.success(request, "Đã xác nhận nhận chìa khóa.")
    return _tiep(request, "so_chia_khoa")


@yeu_cau_quyen(XEM)
def so_kho_xac_minh(request, ma):
    """Trang đối chiếu khi quét QR trên bản in: hiện dòng sổ đúng như đang lưu trên hệ thống."""
    o = (SoRaVaoKho.objects.filter(ma_xac_minh=ma).select_related("kho", "nguoi_ghi", "nguoi_duyet").first()
         or SoBanGiaoChiaKhoa.objects.filter(ma_xac_minh=ma).select_related("kho", "nguoi_ghi", "nguoi_nhan").first())
    if o is None or o.kho not in _ds_kho(request.user, XEM):
        return render(request, "kho/so_xac_minh.html", {"o": None}, status=404)
    return render(request, "kho/so_xac_minh.html", {"o": o, "m09": isinstance(o, SoRaVaoKho)})


@require_POST
@yeu_cau_quyen(GHI)
def so_ra_vao_gio_ra(request, pk):
    with transaction.atomic():
        o = get_object_or_404(SoRaVaoKho.objects.select_for_update().filter(kho__in=_ds_kho(request.user, GHI)),
                              pk=pk)
        gio = parse_time(request.POST.get("gio_ra", "") or "")
        try:
            if o.gio_ra is not None:
                raise ValidationError("Dòng này đã có giờ ra, không sửa được.")
            if gio is None:
                raise ValidationError("Nhập giờ ra.")
            o.gio_ra = gio
            o.full_clean()
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
            return _tiep(request, "so_ra_vao")
        SoRaVaoKho.objects.filter(pk=o.pk).update(gio_ra=gio)
        _ghi_nk(request, f"Ghi giờ ra M09 dòng {o.pk}: {gio:%H:%M}", o, truoc={"gio_ra": None},
                sau={"gio_ra": f"{gio:%H:%M}"})
    messages.success(request, "Đã ghi giờ ra.")
    return _tiep(request, "so_ra_vao")
