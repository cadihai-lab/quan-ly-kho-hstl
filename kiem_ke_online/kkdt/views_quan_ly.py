"""Trang của người quản lý đợt, dùng trên máy tính: tải tệp lên, xem tiến độ, tải kết quả, đóng, xóa."""
import json
from collections import Counter
from functools import wraps

import segno
from django.conf import settings
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.dateparse import parse_datetime
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_http_methods, require_POST

from . import bao_mat, excel, goi
from .models import Dot


def _dau():
    # Đổi mật khẩu quản lý thì mọi phiên cũ hết hiệu lực.
    return salted_hmac("phien-quan-ly", settings.MAT_KHAU_QUAN_LY).hexdigest()


def quan_ly(view):
    @wraps(view)
    def _v(request, *a, **kw):
        if not settings.MAT_KHAU_QUAN_LY or not constant_time_compare(request.session.get("ql", ""), _dau()):
            return redirect("dang_nhap")
        return view(request, *a, **kw)

    return _v


@require_http_methods(["GET", "POST"])
def dang_nhap(request):
    loi, ma = "", 200
    if request.method == "POST":
        if bao_mat.bi_chan(request, "ql", 10):
            loi, ma = "Nhập sai nhiều lần. Đợi 15 phút rồi thử lại.", 429
        elif settings.MAT_KHAU_QUAN_LY and constant_time_compare(request.POST.get("mat_khau", ""),
                                                                 settings.MAT_KHAU_QUAN_LY):
            request.session["ql"] = _dau()
            return redirect("ds_dot")
        else:
            bao_mat.ghi_sai(request, "ql")
            loi = "Sai mật khẩu."
    return render(request, "dang_nhap.html", {"loi": loi}, status=ma)


@require_POST
def dang_xuat(request):
    request.session.flush()
    return redirect("dang_nhap")


@quan_ly
@require_http_methods(["GET", "POST"])
def ds_dot(request):
    if request.method == "POST":
        tep = request.FILES.get("tep")
        try:
            if tep is None or tep.size > settings.TEP_TOI_DA:
                raise goi.TepSai
            du_lieu = json.loads(tep.read().decode("utf-8"))
            ten = " ".join(request.POST.get("ten", "").replace("\x00", "").split())
            dot = goi.tao_dot(du_lieu, ten or "Kiểm kê kho")
        except (ValueError, RecursionError):
            messages.error(request, "Không đọc được tệp. Chọn đúng tệp \"kiem-ke-….json\" lấy từ máy chủ kho.")
            return redirect("ds_dot")
        messages.success(request, "Đã mở đợt kiểm kê. Cho người kiểm quét mã QR dưới đây bằng điện thoại.")
        return redirect("dot", pk=dot.pk)
    return render(request, "ds_dot.html", {"ds": Dot.objects.defer("goi")})


@quan_ly
@require_http_methods(["GET"])
def dot(request, pk):
    d = get_object_or_404(Dot, pk=pk)
    kq = goi.ket_qua(d)
    dem = Counter(x["kq"] for h in kq for x in h["ho_so"])
    ds = [{"ma": h["hop"]["ma"], "vi_tri": h["hop"]["vi_tri"], "tong": len(h["ho_so"]),
           "da": sum(1 for x in h["ho_so"] if x["kq"]), "xong": h["xong"], "nguoi": h["nguoi"],
           "khong_tim_thay": h["khong_tim_thay"]} for h in kq]
    url = request.build_absolute_uri("/") + "#ma=" + d.ma
    return render(request, "dot.html", {
        "dot": d, "ds": ds, "url": url, "xong": sum(h["xong"] for h in ds), "tong_hs": sum(h["tong"] for h in ds),
        "co": dem["CO"], "thieu": dem["THIEU"], "hu_hong": dem["HU_HONG"], "thua": sum(len(h["thua"]) for h in kq),
        "chua_tai": d.seq > d.seq_da_tai, "lay_luc": parse_datetime(d.goi["kho"]["lay_luc"]),
        "qr": mark_safe(segno.make_qr(url, error="m").svg_inline(omitsize=True, border=2))})


@quan_ly
@require_POST
def tai_ket_qua(request, pk):
    d = get_object_or_404(Dot, pk=pk)
    r = HttpResponse(excel.tao(d), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    r["Content-Disposition"] = f'attachment; filename="ket-qua-kiem-ke-{timezone.localtime():%Y%m%d-%H%M}.xlsx"'
    Dot.objects.filter(pk=pk, seq_da_tai__lt=d.seq).update(seq_da_tai=d.seq)
    return r


@quan_ly
@require_POST
def dong(request, pk):
    get_object_or_404(Dot.objects.defer("goi"), pk=pk)
    Dot.objects.filter(pk=pk).update(dang_mo=False)
    messages.success(request, "Đã đóng đợt. Điện thoại không vào được nữa.")
    return redirect("dot", pk=pk)


@quan_ly
@require_POST
def mo(request, pk):
    Dot.objects.filter(pk=pk).update(dang_mo=True)
    messages.success(request, "Đã mở lại đợt.")
    return redirect("dot", pk=pk)


@quan_ly
@require_POST
def xoa(request, pk):
    d = get_object_or_404(Dot.objects.defer("goi"), pk=pk)
    if d.dang_mo:
        messages.error(request, "Đóng đợt trước khi xóa.")
    elif d.seq > d.seq_da_tai and request.POST.get("ma", "").strip().upper() != d.ma:
        messages.error(request, "Chưa tải kết quả mới nhất. Tải kết quả trước, hoặc gõ đúng mã đợt để xóa luôn.")
    else:
        d.delete()
        messages.success(request, "Đã xóa đợt và toàn bộ dữ liệu của đợt trên Internet.")
        return redirect("ds_dot")
    return redirect("dot", pk=pk)
