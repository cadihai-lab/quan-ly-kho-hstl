"""Phòng lập hồ sơ trên hệ thống (QT 2719 Điều 5) và in mẫu M01 bìa, M02 mục lục văn bản, M03 chứng từ kết thúc.

Quyết định 05/12/2026: phòng mở hồ sơ ngay khi bắt đầu công việc (Bước 1), nhập dần văn bản (M02), kết thúc hồ sơ
(Bước 4), rồi đưa hồ sơ đã kết thúc vào đợt nộp lưu. Hồ sơ đang lập: trạng thái NHAP, chưa thuộc đợt nào.
Chỉ người có quyền lập hồ sơ (ho_so.lap_nop_luu) của đơn vị mới thao tác; mọi thao tác ghi nhật ký.
"""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max, Min
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_POST
import segno

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.phan_quyen import co_quyen, don_vi_trong_pham_vi, tu_choi, yeu_cau_quyen
from apps.to_chuc.models import DonVi

from . import dich_vu
from .doc_so import doc_so
from .forms import KetThucHoSoForm, MoHoSoExcelForm, MoHoSoForm, VanBanForm
from .models import ChungTuKetThuc, DotNopLuu, HoSo, VanBanHoSo
from .views import QH, _yeu_cau_xem, ho_so_trong_pham_vi

TT = HoSo.TrangThai
HD = NhatKyHeThong.HanhDong
TOI_DA_VAN_BAN = 500


def _nk(request, hanh_dong, doi_tuong, mo_ta, **kw):
    u = request.user if request.user.is_authenticated else None
    nhat_ky.ghi(hanh_dong, nguoi_dung=u, ten_dang_nhap="" if u else "(không đăng nhập)", dia_chi_ip=lay_ip(request),
                doi_tuong=doi_tuong._meta.label, doi_tuong_id=doi_tuong.pk, mo_ta=mo_ta, **kw)


def _nguoi(request):
    return request.user if request.user.is_authenticated else None


def urls_dang_nhap(hs):
    return {"ket_thuc": reverse("ho_so_ket_thuc", args=[hs.pk]), "sua_bia": reverse("ho_so_sua", args=[hs.pk]),
            "bo_goc": reverse("ho_so_lap", args=[hs.pk]) + "van-ban/",
            "in": {m: reverse("ho_so_in_lap", args=[hs.pk, m]) for m in ("m01", "m02", "m03")},
            "thao_tac": reverse("ho_so_thao_tac_lap", args=[hs.pk, "x"])[:-2],
            "chi_tiet": reverse("ho_so_chi_tiet", args=[hs.pk]), "lap": reverse("ho_so_lap", args=[hs.pk])}


def _dang_lap(qs):
    return qs.filter(trang_thai=TT.NHAP, dot_nop_luu__isnull=True)


def sua_duoc(user, hs):
    """Phòng còn sửa được văn bản, chứng từ kết thúc: hồ sơ đang lập, chưa gửi nộp lưu."""
    return (hs.trang_thai == TT.NHAP and (hs.dot_nop_luu_id is None or hs.dot_nop_luu.sua_duoc)
            and co_quyen(user, QH.LAP, hs.don_vi_id))


def _lay(request, pk):
    return get_object_or_404(ho_so_trong_pham_vi(request.user).select_related(
        "don_vi__don_vi_cha", "loai_ho_so", "phong", "dot_nop_luu"), pk=pk)


def ten_don_vi_tren_bia(don_vi):
    """M01 ghi chú (1): tên đơn vị hình thành hồ sơ, ghi đầy đủ, kèm tên đơn vị chủ quản cấp trên (nếu có)."""
    ds, dv = [], don_vi
    while dv is not None and len(ds) < 10:
        # Hội sở không có tên riêng trên bìa: phòng của Hội sở ghi thẳng dưới Agribank CN Khánh Hòa như trước.
        if dv.loai != dv.Loai.HOI_SO or dv is don_vi:
            ds.append(dv.ten)
        dv = dv.don_vi_cha
    return list(reversed(ds))


@yeu_cau_quyen(QH.LAP)
def ho_so_dang_lap(request):
    """Hồ sơ phòng đang lập, chưa vào đợt nộp lưu. Hồ sơ rời danh sách khi được đưa vào một đợt nộp lưu.

    Lọc theo đơn vị (mặc định: đơn vị của người xem, nếu trong phạm vi), tình trạng và tiêu đề; chia trang.
    """
    from urllib.parse import urlencode

    from django.core.paginator import Paginator

    from apps.danh_muc.dich_vu import _khong_dau

    pham_vi = don_vi_trong_pham_vi(request.user, QH.LAP)
    qs = _dang_lap(HoSo.objects.select_related("don_vi", "chung_tu_ket_thuc", "nguoi_tao", "lap_khong_dang_nhap"))
    qs = qs.filter(don_vi__in=pham_vi)
    ds_don_vi = list(pham_vi.order_by("ma"))
    dv = request.GET.get("don_vi")
    if dv is None:  # lần đầu mở trang: đơn vị của người xem
        dv = str(request.user.don_vi_id) if any(d.pk == request.user.don_vi_id for d in ds_don_vi) else ""
    if dv.isdigit():
        qs = qs.filter(don_vi_id__in=DonVi.ds_id_loc_theo_id(int(dv)))
    tt = request.GET.get("tinh_trang", "")
    if tt == "dang_lap":
        qs = qs.filter(chung_tu_ket_thuc__isnull=True)
    elif tt == "da_ket_thuc":
        qs = qs.filter(chung_tu_ket_thuc__isnull=False)
    q = request.GET.get("q", "").strip()[:100]
    if q:
        qs = qs.filter(tim_kiem__contains=_khong_dau(q))
    trang = Paginator(qs.order_by("-ngay_mo", "-id"), 50).get_page(request.GET.get("trang"))
    return render(request, "ho_so/dang_lap_ds.html", {
        "ds": trang, "trang": trang, "ds_don_vi": ds_don_vi, "dv": dv, "tt": tt, "q": q,
        "tham_so": urlencode({"don_vi": dv, "tinh_trang": tt, "q": q})})


@yeu_cau_quyen(QH.LAP)
def ho_so_mo(request):
    form = MoHoSoForm(request.POST or None, don_vi_cho_phep=don_vi_trong_pham_vi(request.user, QH.LAP),
                      initial={"ngay_mo": timezone.localdate(), "don_vi": request.user.don_vi_id})
    if request.method == "POST" and form.is_valid():
        hs = form.save(commit=False)
        hs.trang_thai = TT.NHAP
        hs.nguoi_tao = request.user
        try:
            with transaction.atomic():
                dich_vu.chuan_bi_ho_so_moi(hs)
                hs.full_clean()
                hs.save()
        except ValidationError as e:
            for k, v in getattr(e, "message_dict", {None: e.messages}).items():
                form.add_error(k if k in form.fields else None, v)
        else:
            _nk(request, HD.TAO, hs, f"Mở hồ sơ (M01): {hs.tieu_de[:200]}")
            messages.success(request, "Đã mở hồ sơ. Nhập dần văn bản trong quá trình giải quyết công việc.")
            return redirect("ho_so_lap", pk=hs.pk)
    return render(request, "ho_so/form.html", {"form": form, "tieu_de": "Mở hồ sơ (Bước 1, bìa M01)",
                                               "chon_luu": True, "mo_excel": True})


TEP_TOI_DA_MB = 20


@yeu_cau_quyen(QH.LAP)
def ho_so_mo_tep_mau(request):
    from . import mo_ho_so_excel as mx
    from .tep_mau import tra_ve

    return tra_ve(mx.tep_mau(request.user), "mau_mo_ho_so_M01.xlsx")


@yeu_cau_quyen(QH.LAP)
def ho_so_mo_excel(request):
    """Mở nhiều hồ sơ (M01) từ Excel: kéo thả tệp, xem trước, báo lỗi từng ô, bấm Mở (tất cả hoặc không)."""
    import hashlib
    import uuid
    from pathlib import Path

    from . import mo_ho_so_excel as mx
    from .tep_mau import tra_ve
    from .views import _thu_muc_tam

    trang = reverse("ho_so_mo_excel")
    khoa = "mo_ho_so_excel"
    phien = request.session.get(khoa)

    def bo_phien():
        if phien:
            (_thu_muc_tam() / phien["tep_tam"]).unlink(missing_ok=True)
        request.session.pop(khoa, None)

    def trang_tai_len(form):
        return render(request, "ho_so/mo_excel.html", {
            "form": form, "chua_co_danh_muc": not mx.danh_muc_hieu_luc(), "toi_da": mx.TOI_DA_DONG,
            "toi_da_mb": TEP_TOI_DA_MB})

    if request.method == "POST" and "tep" in request.FILES:
        form = MoHoSoExcelForm(request.POST, request.FILES)
        if not form.is_valid():
            return trang_tai_len(form)
        tep = form.cleaned_data["tep"]
        if tep.size > TEP_TOI_DA_MB * 1024 * 1024:
            messages.error(request, f"Tệp {tep.name} nặng quá {TEP_TOI_DA_MB} MB. Hãy chia nhỏ tệp.")
            return redirect(trang)
        noi_dung = tep.read()
        sha = hashlib.sha256(noi_dung).hexdigest()
        if dich_vu.da_nhap_tep(sha):
            messages.error(request, f"Tệp {tep.name} đã được nhập trước đây (trùng nội dung), không nhập lại để "
                                    "tránh mở trùng hồ sơ.")
            return redirect(trang)
        try:
            mx.doc_tep(noi_dung, tep.name)
        except ValidationError as e:
            messages.error(request, f"Tệp {tep.name}: " + " ".join(e.messages))
            return redirect(trang)
        duong_dan = _thu_muc_tam() / f"{uuid.uuid4().hex}.tam"
        duong_dan.write_bytes(noi_dung)
        bo_phien()
        request.session[khoa] = {"tep_tam": duong_dan.name, "ten": Path(tep.name).name[:150], "sha": sha}
        return redirect(trang)
    if request.GET.get("huy"):
        bo_phien()
        return redirect(trang)
    if not phien or not (_thu_muc_tam() / phien["tep_tam"]).exists():
        request.session.pop(khoa, None)
        return trang_tai_len(MoHoSoExcelForm())

    try:
        du_lieu = mx.doc_tep((_thu_muc_tam() / phien["tep_tam"]).read_bytes(), phien["ten"])
    except ValidationError as e:
        bo_phien()
        messages.error(request, " ".join(e.messages))
        return redirect(trang)
    if request.GET.get("tai_loi"):
        _, loi = mx.kiem_tra(du_lieu, user=request.user)
        goc = Path(phien["ten"]).stem.encode("ascii", "ignore").decode() or "tep"
        return tra_ve(mx.tep_danh_dau_loi(du_lieu, loi), f"danh_dau_loi_{goc[:60]}.xlsx")
    if request.method == "POST" and "nhap" in request.POST:
        try:
            moi = mx.nhap(du_lieu, user=request.user, ten_tep=phien["ten"], sha256=phien["sha"])
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        else:
            bo_phien()
            messages.success(request, f"Đã mở {len(moi)} hồ sơ từ tệp {phien['ten']}. Nhập dần văn bản (mục lục) "
                                      "vào từng hồ sơ, hoặc nhập mục lục bằng Excel.")
            return redirect("ho_so_dang_lap")
    ket_qua, loi = mx.kiem_tra(du_lieu, user=request.user)
    return render(request, "ho_so/mo_excel_xem.html", {
        "phien": phien, "du_lieu": du_lieu, "ket_qua": ket_qua, "loi": loi, "so_dong": len(du_lieu["ds"]),
        "so_dong_loi": len({x.dong for x in loi}), "so_luu_y": sum(bool(k["luu_y"]) for k in ket_qua),
        "form": MoHoSoExcelForm()})


def trang_lap(request, hs, duoc_sua, urls, them=None):
    form = VanBanForm(request.POST or None, ho_so=hs, initial={
        "stt": (hs.van_ban.aggregate(m=Max("stt"))["m"] or 0) + 1})
    if request.method == "POST":
        if not duoc_sua:
            return tu_choi(request, "Hồ sơ không còn ở bước phòng lập")
        if hs.van_ban.count() >= TOI_DA_VAN_BAN:
            messages.error(request, f"Một hồ sơ tối đa {TOI_DA_VAN_BAN} dòng văn bản.")
            return redirect(urls["lap"])
        if form.is_valid():
            vb = form.save(commit=False)
            vb.ho_so = hs
            vb.nguoi_ghi = _nguoi(request)
            vb.save()
            _nk(request, HD.TAO, vb, f"Thêm văn bản số TT {vb.stt} vào hồ sơ {hs.pk}: {vb.trich_yeu[:200]}")
            messages.success(request, f"Đã thêm văn bản số TT {vb.stt}.")
            return redirect(urls["lap"])
    ct = ChungTuKetThuc.objects.filter(ho_so=hs).first()
    return render(request, "ho_so/lap.html", {
        "hs": hs, "ds": hs.van_ban.all(), "form": form if duoc_sua else None, "duoc_sua": duoc_sua, "ct": ct,
        "ten_dv": ten_don_vi_tren_bia(hs.don_vi), "urls": urls, **(them or {})})


def bo_van_ban(request, hs, vb, url_lap):
    """Bỏ một dòng văn bản nhập nhầm khi hồ sơ còn đang lập (chưa gửi nộp lưu). Ghi nhật ký kèm nội dung dòng."""
    o = get_object_or_404(VanBanHoSo, pk=vb, ho_so=hs)
    du_lieu = {"stt": o.stt, "so_ky_hieu": o.so_ky_hieu, "ngay": str(o.ngay or ""), "trich_yeu": o.trich_yeu,
               "tac_gia": o.tac_gia, "to_so": o.to_so, "ghi_chu": o.ghi_chu}
    _nk(request, HD.SUA, hs, f"Bỏ văn bản số TT {o.stt} khỏi hồ sơ đang lập", du_lieu_truoc=du_lieu)
    o.delete()
    messages.success(request, f"Đã bỏ văn bản số TT {du_lieu['stt']}.")
    return redirect(url_lap)


def trang_ket_thuc(request, hs, url_lap):
    ct = ChungTuKetThuc.objects.filter(ho_so=hs).first()
    goi_y = {}
    if ct is None:
        agg = hs.van_ban.aggregate(a=Min("ngay"), b=Max("ngay"))
        goi_y = {"ngay_lap": timezone.localdate(), "tu_so": "1" if hs.so_to_trang else "",
                 "den_so": str(hs.so_to_trang or ""),
                 "ghi_muc_luc": hs.thoi_han_loai == "VINH_VIEN"}
        if agg["a"] and not hs.thoi_gian_bat_dau:
            hs.thoi_gian_bat_dau = agg["a"].strftime("%d/%m/%Y")
        if agg["b"] and not hs.thoi_gian_ket_thuc:
            hs.thoi_gian_ket_thuc = agg["b"].strftime("%d/%m/%Y")
    form = KetThucHoSoForm(request.POST or None, instance=ct, ho_so=hs, initial=goi_y)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            hs.save()
            ct = form.save(commit=False)
            ct.ho_so = hs
            ct.nguoi_lap = _nguoi(request)
            ct.save()
        _nk(request, HD.SUA, hs, f"{'Sửa' if goi_y == {} else 'Kết thúc hồ sơ,'} chứng từ kết thúc (M03): "
                                 f"{hs.ma}, {hs.so_to_trang} tờ",
            du_lieu_sau={"ma": hs.ma, "so_to": hs.so_to_trang, "tu_so": ct.tu_so, "den_so": ct.den_so,
                         "so_trung": ct.so_trung, "so_khuyet": ct.so_khuyet, "ghi_muc_luc": ct.ghi_muc_luc})
        messages.success(request, "Đã kết thúc hồ sơ. In bìa M01 và mục lục M02 hoặc chứng từ kết thúc M03, "
                                  "sau đó đưa hồ sơ vào đợt nộp lưu khi đến hạn.")
        return redirect(url_lap)
    return render(request, "ho_so/form.html", {"form": form, "tieu_de": f"Kết thúc hồ sơ (Bước 4): {hs.tieu_de[:80]}"})


def thao_tac_lap(request, hs, viec, url_lap, url_sau_huy=None):
    """Nút trên trang lập hồ sơ: "nop" nộp lưu (vào đợt đang lập của đơn vị), "rut" rút khỏi đợt chưa gửi,
    "huy" hủy hồ sơ chưa vào đợt (giữ vết). Dùng chung cho người đăng nhập và đường dẫn không đăng nhập."""
    try:
        if viec == "nop":
            dot, moi = dich_vu.nop_luu_ho_so_da_lap(hs, _nguoi(request))
            _nk(request, HD.SUA, hs, f"Nộp lưu hồ sơ đã lập vào đợt nộp lưu {dot.pk}"
                                     + (" (tạo đợt mới)" if moi else ""))
            messages.success(request, f"Đã đưa hồ sơ vào đợt nộp lưu số {dot.pk} của {hs.don_vi.ten}. Người có tài "
                                      "khoản của phòng kiểm tra đợt, in M04, M05 và bấm Gửi lưu trữ.")
        elif viec == "rut":
            dot_id = hs.dot_nop_luu_id
            dich_vu.bo_khoi_dot_nop_luu(hs, _nguoi(request))
            if not request.user.is_authenticated:
                _nk(request, HD.SUA, hs, f"Rút hồ sơ khỏi đợt nộp lưu {dot_id}")
            messages.success(request, "Đã rút hồ sơ khỏi đợt nộp lưu, hồ sơ trở về đang lập.")
        elif viec == "huy":
            dich_vu.huy_ho_so_dang_lap(hs)
            _nk(request, HD.SUA, hs, f"Hủy hồ sơ đang lập (giữ vết): {hs.tieu_de[:200]}",
                du_lieu_truoc={"trang_thai": TT.NHAP}, du_lieu_sau={"trang_thai": TT.HUY_NHAP})
            messages.success(request, "Đã hủy hồ sơ. Hồ sơ không còn trong danh sách đang lập; thông tin vẫn được "
                                      "giữ trên hệ thống.")
        else:
            raise Http404
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
        return redirect(url_lap)
    # Hồ sơ đã hủy không còn trang lập: về danh sách (người đăng nhập) hoặc trang chung (không đăng nhập).
    return redirect(url_sau_huy if viec == "huy" and url_sau_huy else url_lap)


def trang_in(request, hs, mau):
    if mau not in ("m01", "m02", "m03"):
        raise Http404
    ct = ChungTuKetThuc.objects.filter(ho_so=hs).first()
    qr = None
    if mau == "m01" and hs.ma:
        # QR chỉ chứa mã hồ sơ (như nhãn QR hồ sơ), không chứa đường dẫn hay dữ liệu khác.
        qr = mark_safe(segno.make_qr(hs.ma, error="m").svg_inline(omitsize=True, border=2))
    return render(request, f"ho_so/in_{mau}.html", {
        "hs": hs, "ct": ct, "ds": hs.van_ban.all(), "qr": qr, "ten_dv": ten_don_vi_tren_bia(hs.don_vi),
        "so_to_chu": doc_so(hs.so_to_trang) if hs.so_to_trang else ""})


@_yeu_cau_xem
def ho_so_lap(request, pk):
    # Đường dẫn cũ của hồ sơ đã hủy (đánh dấu trang, nút Quay lại): báo rõ rồi về danh sách thay vì trang 404.
    da_huy = HoSo.objects.filter(pk=pk, trang_thai=TT.HUY_NHAP).first()
    if da_huy is not None and (co_quyen(request.user, QH.LAP, da_huy.don_vi_id)
                               or co_quyen(request.user, QH.XEM_TAT_CA)):
        messages.info(request, "Hồ sơ này đã hủy nên không còn trang lập. Thông tin vẫn được giữ trên hệ thống.")
        return redirect("ho_so_dang_lap")
    hs = _lay(request, pk)
    return trang_lap(request, hs, sua_duoc(request.user, hs), urls_dang_nhap(hs))


@require_POST
@yeu_cau_quyen(QH.LAP)
def van_ban_xoa(request, pk, vb):
    hs = _lay(request, pk)
    if not sua_duoc(request.user, hs):
        return tu_choi(request, "Hồ sơ không còn ở bước phòng lập")
    return bo_van_ban(request, hs, vb, reverse("ho_so_lap", args=[hs.pk]))


@yeu_cau_quyen(QH.LAP)
def ho_so_ket_thuc(request, pk):
    hs = _lay(request, pk)
    if not sua_duoc(request.user, hs):
        return tu_choi(request, "Hồ sơ không còn ở bước phòng lập")
    return trang_ket_thuc(request, hs, reverse("ho_so_lap", args=[hs.pk]))


@require_POST
@yeu_cau_quyen(QH.LAP)
def ho_so_thao_tac(request, pk, viec):
    hs = _lay(request, pk)
    if not co_quyen(request.user, QH.LAP, hs.don_vi_id):
        return tu_choi(request, "Hồ sơ thuộc đơn vị ngoài phạm vi")
    return thao_tac_lap(request, hs, viec, reverse("ho_so_lap", args=[hs.pk]), reverse("ho_so_dang_lap"))


@_yeu_cau_xem
def ho_so_in_lap(request, pk, mau):
    return trang_in(request, _lay(request, pk), mau)


@yeu_cau_quyen(QH.LAP)
def dot_ho_so_da_lap(request, pk):
    """Đưa hồ sơ phòng đã lập và đã kết thúc vào đợt nộp lưu (đợt chưa gửi, cùng đơn vị)."""
    dot = get_object_or_404(
        DotNopLuu.objects.exclude(trang_thai=DotNopLuu.TrangThai.DA_XOA).select_related("don_vi"), pk=pk)
    if not co_quyen(request.user, QH.LAP, dot.don_vi_id):
        return tu_choi(request, "Đợt thuộc đơn vị ngoài phạm vi")
    ds = _dang_lap(HoSo.objects.filter(don_vi=dot.don_vi, chung_tu_ket_thuc__isnull=False)).order_by("ngay_mo", "id")
    if request.method == "POST":
        ids = [int(i) for i in request.POST.getlist("id") if i.isdigit()]
        with transaction.atomic():
            dot = DotNopLuu.objects.select_for_update().get(pk=dot.pk)
            if not dot.sua_duoc:
                messages.error(request, "Đợt nộp lưu đã gửi, không thêm được hồ sơ.")
                return redirect("dot_nop_luu_chi_tiet", pk=dot.pk)
            chon = list(ds.select_for_update().filter(pk__in=ids))
            for hs in chon:
                hs.dot_nop_luu = dot
                hs.save(update_fields=["dot_nop_luu"])
                _nk(request, HD.SUA, hs, f"Đưa hồ sơ đã lập {hs.ma} vào đợt nộp lưu {dot.pk}")
        messages.success(request, f"Đã đưa {len(chon)} hồ sơ vào đợt.")
        return redirect("dot_nop_luu_chi_tiet", pk=dot.pk)
    return render(request, "ho_so/dot_ho_so_da_lap.html", {"dot": dot, "ds": ds})
