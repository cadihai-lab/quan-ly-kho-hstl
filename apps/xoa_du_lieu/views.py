from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from apps.danh_muc.dich_vu import _khong_dau
from apps.tai_khoan.phan_quyen import tu_choi, yeu_cau_quyen

from . import dich_vu
from .dich_vu import LOAI

MOI_LAN = 100


@yeu_cau_quyen(dich_vu.XOA_TAT_CA)
def quan_tri(request):
    """Trang của quản trị: mọi loại dữ liệu trong phạm vi được giao, tìm và chọn nhiều dòng để xóa."""
    ma = request.GET.get("loai", "")
    ma = ma if ma in LOAI else "danh-muc"
    lx = LOAI[ma]
    qs = dich_vu.trong_pham_vi_quan_tri(request.user, lx)
    q = request.GET.get("q", "").strip()[:100]
    if q:
        dk = Q()
        for t in lx.tim:
            dk |= Q(**{t: _khong_dau(q) if t.startswith("tim_kiem") else q})
        if q.isdigit() and len(q) < 10:
            dk |= Q(pk=int(q))
        qs = qs.filter(dk)
    trang = Paginator(qs.order_by("-pk"), 50).get_page(request.GET.get("trang"))
    dong = [{"o": o, "ten": dich_vu.ten_hien_thi(o), "tt": dich_vu.trang_thai_chu(o), "nhap": lx.chua_duyet(o)}
            for o in trang]
    return render(request, "xoa_du_lieu/quan_tri.html", {
        "ds_loai": [(k, v.ten) for k, v in LOAI.items()], "loai": ma, "lx": lx, "trang": trang, "dong": dong, "q": q,
        "tham_so": urlencode({"loai": ma, "q": q})})


@login_required
def xac_nhan(request, loai):
    """GET ?id=..&id=..: nêu rõ sẽ mất gì. POST: xóa. Quyền kiểm tra theo từng đối tượng, cả hai lần."""
    lx = LOAI.get(loai)
    if lx is None:
        raise Http404
    nguon = request.POST if request.method == "POST" else request.GET
    ids = {int(i) for i in nguon.getlist("id") if i.isdigit() and len(i) < 19}
    ve = nguon.get("ve", "")
    if not url_has_allowed_host_and_scheme(ve, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        ve = reverse(lx.trang_ds)
    if not ids or len(ids) > MOI_LAN:
        messages.error(request, "Chọn ít nhất một dòng để xóa." if not ids else f"Mỗi lần xóa tối đa {MOI_LAN} dòng.")
        return redirect(ve)
    ds = list(dich_vu.con_lai(lx).filter(pk__in=ids).order_by("pk"))
    if not ds:
        messages.error(request, "Dữ liệu đã được xóa hoặc không còn tồn tại.")
        return redirect(ve)
    if any(not dich_vu.duoc_xoa(request.user, lx, o) for o in ds):
        return tu_choi(request, f"Không được xóa {lx.ten.lower()} này: đã được phê duyệt hoặc ngoài phạm vi của bạn")
    loi = []
    if request.method == "POST":
        try:
            n = dich_vu.xoa(loai, ids, request.user, request.POST.get("ly_do", ""))
        except ValidationError as e:
            loi = e.messages
        else:
            messages.success(request, f"Đã xóa {n} mục: {lx.ten.lower()}.")
            return redirect(ve)
    dong = [{"o": o, "ten": dich_vu.ten_hien_thi(o), "tt": dich_vu.trang_thai_chu(o), "nhap": lx.chua_duyet(o),
             "he_qua": lx.he_qua(o), "chan": lx.chan(o)} for o in ds]
    return render(request, "xoa_du_lieu/xac_nhan.html", {
        "lx": lx, "loai": loai, "dong": dong, "ve": ve, "loi": loi, "can_ly_do": any(not d["nhap"] for d in dong),
        "bi_chan": any(d["chan"] for d in dong), "ly_do": request.POST.get("ly_do", "")})
