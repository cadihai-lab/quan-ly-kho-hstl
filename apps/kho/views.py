import segno
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import Http404
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_POST

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.phan_quyen import co_quyen, don_vi_trong_pham_vi, tu_choi, yeu_cau_quyen

from . import dich_vu
from .forms import DiChuyenForm, HopForm, ViTriForm
from .models import Hop, ViTri


class QK:
    XEM = "kho.xem"
    VI_TRI = "kho.quan_ly_vi_tri"
    HOP = "kho.quan_ly_hop"


def _trong_pham_vi(request, ma_quyen, vi_tri):
    if not dich_vu.vi_tri_trong_pham_vi(request.user, ma_quyen).filter(pk=vi_tri.pk).exists():
        return tu_choi(request, "Vị trí thuộc kho ngoài phạm vi được giao")
    return None


@yeu_cau_quyen(QK.XEM)
def kho_ds(request):
    """Mỗi kho: số liệu, sơ đồ mặt bằng (nếu đã nạp) và cây vị trí thu gọn."""
    from apps.ho_so.models import HoSo

    qs = dich_vu.vi_tri_trong_pham_vi(request.user, QK.XEM).annotate(
        hop_truc_tiep=Count("hop", filter=Q(hop__con_su_dung=True)))
    trong_kho = HoSo.objects.filter(trang_thai__in=(HoSo.TrangThai.TRONG_KHO, HoSo.TrangThai.CHO_HUY))
    hs_truc_tiep = {}
    for truong in ("hop__vi_tri_id", "vi_tri_id"):
        for vt_id, n in trong_kho.filter(**{f"{truong}__isnull": False}).values_list(truong).annotate(n=Count("id")):
            hs_truc_tiep[vt_id] = hs_truc_tiep.get(vt_id, 0) + n
    theo_cha = {}
    for v in qs.order_by("ma"):
        theo_cha.setdefault(v.vi_tri_cha_id, []).append(v)
    tat_ca = {v.pk for ds in theo_cha.values() for v in ds}
    tong, tong_hs, tang, ke = {}, {}, {}, {}

    def dem(v):
        con = theo_cha.get(v.pk, [])
        for c in con:
            dem(c)
        tong[v.pk] = v.hop_truc_tiep + sum(tong[c.pk] for c in con)
        tong_hs[v.pk] = hs_truc_tiep.get(v.pk, 0) + sum(tong_hs[c.pk] for c in con)
        # Chỉ đếm tầng kệ, kệ đang sử dụng (vd. tầng 6 của kệ thực tế chỉ có 5 tầng thì không đếm).
        tang[v.pk] = (v.loai == ViTri.Loai.NGAN and v.con_su_dung) + sum(tang[c.pk] for c in con)
        ke[v.pk] = (v.loai == ViTri.Loai.KE and v.con_su_dung) + sum(ke[c.pk] for c in con)

    goc = [v for k, ds in theo_cha.items() if k is None or k not in tat_ca for v in ds]
    tim, tim_thay, tim_loi = (request.GET.get("tim") or "").strip(), None, ""
    if tim:  # tìm một hồ sơ (trong phạm vi được xem) để tô vị trí của nó trên sơ đồ
        from apps.ho_so.views import ho_so_trong_pham_vi

        tim_thay = (ho_so_trong_pham_vi(request.user).filter(ma__iexact=tim)
                    .select_related("hop__vi_tri", "vi_tri").first())
        if tim_thay is None:
            tim_loi = "Không thấy hồ sơ có mã này trong phạm vi anh/chị được xem."
        elif tim_thay.vi_tri_thuc is None:
            tim_loi = "Hồ sơ này chưa được xếp vào vị trí nào trong kho."
    vt_tim = tim_thay.vi_tri_thuc if tim_thay and not tim_loi else None
    ds_kho = []
    ve_duoc = set(dich_vu.vi_tri_trong_pham_vi(request.user, QK.VI_TRI)
                  .filter(loai=ViTri.Loai.KHO, con_su_dung=True).values_list("pk", flat=True)) \
        if co_quyen(request.user, QK.VI_TRI) else set()
    # Bảng dãy, kệ, tầng của một kho (vài trăm dòng) chỉ dựng khi người dùng mở mục đó (?cay=<id kho>), không dựng
    # sẵn trong trang: trang nhẹ hơn nhiều, máy chủ Render free và điện thoại vẽ nhanh hơn.
    cay_kho = request.GET.get("cay", "")
    for g in goc:
        dem(g)
        if cay_kho:
            if str(g.pk) != cay_kho:
                continue
            cay = []

            def duyet(v, sau):
                cay.append((v, min(sau, 4), tong[v.pk], tong_hs[v.pk]))
                for c in theo_cha.get(v.pk, []):
                    duyet(c, sau + 1)

            for c in theo_cha.get(g.pk, []):
                duyet(c, 0)
            ngu_canh = {"kho": g, "cay": cay, "url_vi_tri": reverse("vi_tri_chi_tiet", args=[0])[:-2]}
            if request.headers.get("X-Cay-Kho"):
                return render(request, "kho/_cay_kho.html", ngu_canh)
            return render(request, "kho/cay_kho.html", ngu_canh)

        def dem_con(v):
            return sum(1 + dem_con(c) for c in theo_cha.get(v.pk, []))

        so_vi_tri = dem_con(g)
        so_do = None
        if g.loai == ViTri.Loai.KHO and g.so_do:
            o = dich_vu.so_lieu_so_do(g, vt_tim if vt_tim is not None and vt_tim.kho_goc.pk == g.pk else None)
            so_do = {"ve": g.so_do, "o": o, "url": reverse("vi_tri_chi_tiet", args=[0]),
                     "url_tra_cuu": reverse("ho_so_ds"), "url_nhan": reverse("vi_tri_nhan_qr", args=[0])}
        ds_kho.append({"kho": g, "so_hop": tong[g.pk], "so_ho_so": tong_hs[g.pk], "so_tang": tang[g.pk], "so_ke": ke[g.pk],
                       "so_vi_tri": so_vi_tri, "so_do": so_do, "id_du_lieu": f"so-do-{g.pk}",
                       "ve_duoc": g.pk in ve_duoc})
    if cay_kho:
        raise Http404("Không có kho này trong phạm vi được xem.")
    ds_kho.sort(key=lambda k: (k["so_do"] is None, k["kho"].ma))  # kho đã có sơ đồ lên trước
    if vt_tim is not None:  # kho chứa hồ sơ tìm thấy lên đầu
        ds_kho.sort(key=lambda k: k["kho"].pk != vt_tim.kho_goc.pk)
    return render(request, "kho/kho_ds.html", {
        "ds_kho": ds_kho, "co_quyen_sua": co_quyen(request.user, QK.VI_TRI),
        "tim": tim, "tim_thay": tim_thay if vt_tim is not None else None, "vt_tim": vt_tim, "tim_loi": tim_loi})


@yeu_cau_quyen(QK.XEM)
def vi_tri_chi_tiet(request, pk):
    vt = get_object_or_404(ViTri, pk=pk)
    if (r := _trong_pham_vi(request, QK.XEM, vt)) is not None:
        return r
    kho = vt.kho_goc
    so_do = None
    if kho.so_do:
        so_do = {"ve": kho.so_do, "o": dich_vu.so_lieu_so_do(kho, vt), "url": reverse("vi_tri_chi_tiet", args=[0])}
    from django.db.models import Q

    from apps.ho_so.models import HoSo

    ids = vt.ds_id_hau_due() | {vt.pk}
    trong_kho = HoSo.objects.filter(trang_thai__in=(HoSo.TrangThai.TRONG_KHO, HoSo.TrangThai.CHO_HUY))
    ds_ho_so = trong_kho.filter(Q(hop__vi_tri_id__in=ids) | Q(vi_tri_id__in=ids)).select_related(
        "hop", "vi_tri", "don_vi").order_by("ma", "pk")
    return render(request, "kho/vi_tri_chi_tiet.html", {
        "so_do": so_do, "kho": kho, "ds_ho_so": ds_ho_so[:200],
        "so_ho_so": trong_kho.filter(Q(hop__vi_tri_id__in=ids) | Q(vi_tri_id__in=ids)).count(),
        "so_de_roi": trong_kho.filter(vi_tri_id__in=ids).count(),
        "vt": vt, "con": vt.vi_tri_con.order_by("ma"), "hop": vt.hop.select_related("don_vi").order_by("ma"),
        "so_hop": vt.so_hop(), "co_quyen_sua": co_quyen(request.user, QK.VI_TRI),
        "co_quyen_hop": co_quyen(request.user, QK.HOP),
    })


@yeu_cau_quyen(QK.VI_TRI)
def vi_tri_them(request):
    pham_vi = dich_vu.vi_tri_trong_pham_vi(request.user, QK.VI_TRI)
    ban_dau = {}
    if cha := request.GET.get("cha"):
        cha_obj = pham_vi.filter(pk=cha).first()
        if cha_obj:
            thu_tu = list(ViTri.Loai.values)
            i = thu_tu.index(cha_obj.loai)
            ban_dau = {"vi_tri_cha": cha_obj.pk, "loai": thu_tu[min(i + 1, len(thu_tu) - 1)]}
    else:
        ban_dau = {"loai": ViTri.Loai.KHO}
    form = ViTriForm(request.POST or None, initial=ban_dau, vi_tri_cho_phep=pham_vi,
                     don_vi_cho_phep=don_vi_trong_pham_vi(request.user, QK.VI_TRI))
    if request.method == "POST" and form.is_valid():
        vt = form.save()
        messages.success(request, f"Đã thêm {vt}.")
        return redirect("vi_tri_chi_tiet", pk=vt.pk)
    return render(request, "kho/form.html", {"form": form, "tieu_de": "Thêm vị trí kho"})


@yeu_cau_quyen(QK.VI_TRI)
def vi_tri_sua(request, pk):
    vt = get_object_or_404(ViTri, pk=pk)
    if (r := _trong_pham_vi(request, QK.VI_TRI, vt)) is not None:
        return r
    form = ViTriForm(request.POST or None, instance=vt,
                     vi_tri_cho_phep=dich_vu.vi_tri_trong_pham_vi(request.user, QK.VI_TRI),
                     don_vi_cho_phep=don_vi_trong_pham_vi(request.user, QK.VI_TRI))
    if request.method == "POST" and form.is_valid():
        if not form.cleaned_data["con_su_dung"] and vt.so_hop():
            form.add_error("con_su_dung", "Còn hộp trong vị trí này. Hãy chuyển hộp đi trước.")
        else:
            form.save()
            messages.success(request, "Đã lưu.")
            return redirect("vi_tri_chi_tiet", pk=vt.pk)
    return render(request, "kho/form.html", {"form": form, "tieu_de": f"Sửa {vt}"})


@yeu_cau_quyen(QK.XEM)
def hop_ds(request):
    vt = dich_vu.vi_tri_trong_pham_vi(request.user, QK.XEM)
    qs = Hop.objects.filter(vi_tri__in=vt).select_related("vi_tri", "don_vi")
    tu_khoa = request.GET.get("q", "").strip()
    if tu_khoa:
        qs = qs.filter(Q(ma__icontains=tu_khoa) | Q(ghi_chu__icontains=tu_khoa) | Q(vi_tri__ma__icontains=tu_khoa))
    if request.GET.get("ngung") != "1":
        qs = qs.filter(con_su_dung=True)
    # Quét QR (chỉ chứa số hộp) rồi tìm đúng 1 kết quả thì mở luôn hộp đó.
    if tu_khoa and (dung := qs.filter(ma__iexact=tu_khoa).first()):
        return redirect("hop_chi_tiet", pk=dung.pk)
    trang = Paginator(qs, 50).get_page(request.GET.get("trang"))
    return render(request, "kho/hop_ds.html", {"trang": trang, "tu_khoa": tu_khoa,
                                               "tham_so": f"q={tu_khoa}" if tu_khoa else "",
                                               "co_quyen_hop": co_quyen(request.user, QK.HOP)})


def _hop_trong_pham_vi(request, ma_quyen, hop):
    return _trong_pham_vi(request, ma_quyen, hop.vi_tri)


@yeu_cau_quyen(QK.XEM)
def hop_chi_tiet(request, pk):
    hop = get_object_or_404(Hop.objects.select_related("vi_tri", "don_vi"), pk=pk)
    if (r := _hop_trong_pham_vi(request, QK.XEM, hop)) is not None:
        return r
    return render(request, "kho/hop_chi_tiet.html", {
        "hop": hop, "lich_su": hop.lich_su.select_related("tu_vi_tri", "den_vi_tri", "nguoi_thuc_hien"),
        "co_quyen_hop": co_quyen(request.user, QK.HOP),
        "form_di_chuyen": DiChuyenForm(vi_tri_cho_phep=dich_vu.vi_tri_trong_pham_vi(request.user, QK.HOP)),
    })


@yeu_cau_quyen(QK.HOP)
def hop_them(request):
    pham_vi = dich_vu.vi_tri_trong_pham_vi(request.user, QK.HOP)
    form = HopForm(request.POST or None, initial={"vi_tri": request.GET.get("vi_tri")}, vi_tri_cho_phep=pham_vi)
    if request.method == "POST" and form.is_valid():
        try:
            hop = dich_vu.tao_hop(form.save(commit=False), request.user)
        except ValidationError as e:
            form.add_error("vi_tri", e)
        else:
            messages.success(request, f"Đã thêm {hop}.")
            return redirect("hop_chi_tiet", pk=hop.pk)
    return render(request, "kho/form.html", {"form": form, "tieu_de": "Thêm hộp/cặp/bìa"})


@yeu_cau_quyen(QK.HOP)
def hop_sua(request, pk):
    hop = get_object_or_404(Hop, pk=pk)
    if (r := _hop_trong_pham_vi(request, QK.HOP, hop)) is not None:
        return r
    dang_dung = hop.con_su_dung
    form = HopForm(request.POST or None, instance=hop)
    if request.method == "POST" and form.is_valid():
        if form.cleaned_data["con_su_dung"] and not dang_dung:
            try:
                dich_vu.kiem_tra_suc_chua(hop.vi_tri)
            except ValidationError as e:
                form.add_error("con_su_dung", e)
                return render(request, "kho/form.html", {"form": form, "tieu_de": f"Sửa {hop}"})
        form.save()
        messages.success(request, "Đã lưu.")
        return redirect("hop_chi_tiet", pk=hop.pk)
    return render(request, "kho/form.html", {"form": form, "tieu_de": f"Sửa {hop}"})


@require_POST
@yeu_cau_quyen(QK.HOP)
def hop_di_chuyen(request, pk):
    hop = get_object_or_404(Hop, pk=pk)
    if (r := _hop_trong_pham_vi(request, QK.HOP, hop)) is not None:
        return r
    form = DiChuyenForm(request.POST, vi_tri_cho_phep=dich_vu.vi_tri_trong_pham_vi(request.user, QK.HOP))
    if form.is_valid():
        try:
            dich_vu.di_chuyen_hop(hop, form.cleaned_data["den_vi_tri"], form.cleaned_data["ly_do"], request.user)
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        else:
            messages.success(request, "Đã di chuyển hộp.")
    else:
        for loi in form.errors.values():
            messages.error(request, " ".join(loi))
    return redirect("hop_chi_tiet", pk=hop.pk)


@yeu_cau_quyen(QK.HOP)
def vi_tri_nhan_qr(request, pk):
    """Nhãn QR cho tầng kệ (ngăn): dán ở mép tầng để quét khi kiểm kê, giao nhận hồ sơ để rời.

    Đây là nhãn nội bộ của ứng dụng, không phải mẫu M08 của QT 2719 (M08 dành cho hộp/cặp). QR chỉ chứa mã vị trí.
    """
    vt = get_object_or_404(ViTri.objects.select_related("kho"), pk=pk)
    if (r := _trong_pham_vi(request, QK.HOP, vt)) is not None:
        return r
    ids = vt.ds_id_hau_due() | {vt.pk}
    ds = list(ViTri.objects.filter(pk__in=ids, loai=ViTri.Loai.NGAN, con_su_dung=True).order_by("ma")[:600])
    kho = vt.kho_goc
    nhan = [{"vt": n, "qr": mark_safe(segno.make_qr(n.ma, error="m").svg_inline(omitsize=True, border=4))} for n in ds]
    if ds:
        nhat_ky.ghi(NhatKyHeThong.HanhDong.IN_NHAN, nguoi_dung=request.user, dia_chi_ip=lay_ip(request),
                    doi_tuong="kho.ViTri", doi_tuong_id=vt.pk,
                    mo_ta=f"In nhãn QR cho {len(ds)} tầng kệ thuộc {vt.ma}")
    return render(request, "kho/nhan_tang_qr.html", {"nhan": nhan, "kho": kho, "vt": vt})


@yeu_cau_quyen(QK.HOP)
def hop_nhan(request):
    """Trang in nhãn M08 (QT 2719): 120 x 90 mm, thêm mã QR chứa số hộp."""
    ids = [int(i) for i in request.GET.getlist("id") if i.isdigit()][:200]
    pham_vi = dich_vu.vi_tri_trong_pham_vi(request.user, QK.HOP)
    ds = list(Hop.objects.filter(pk__in=ids, vi_tri__in=pham_vi).select_related("vi_tri__kho", "vi_tri", "don_vi"))
    nhan = []
    for h in ds:
        kho = h.vi_tri.kho_goc
        # QR thường (không dùng Micro QR: camera điện thoại phần lớn không đọc được Micro QR).
        qr = segno.make_qr(h.ma, error="m").svg_inline(omitsize=True, border=4)
        nhan.append({"hop": h, "kho": kho, "qr": mark_safe(qr)})
    if ds:
        nhat_ky.ghi(NhatKyHeThong.HanhDong.IN_NHAN, nguoi_dung=request.user, dia_chi_ip=lay_ip(request),
                    doi_tuong="kho.Hop", mo_ta=f"In nhãn M08 cho {len(ds)} hộp: " + ", ".join(h.ma for h in ds)[:500])
    return render(request, "kho/nhan_m08.html", {"nhan": nhan})
