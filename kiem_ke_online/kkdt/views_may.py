"""API cho điện thoại. Không dùng cookie: thẻ gửi trong tiêu đề X-The nên không cần CSRF."""
import hashlib
import json
import time
import uuid
from functools import lru_cache

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.gzip import gzip_page
from django.views.decorators.http import require_GET, require_POST

from . import bao_mat, goi
from .models import Dot

HET = "Đợt kiểm kê này đã đóng."


def _loi(ma, tb):
    return JsonResponse({"loi": tb}, status=ma)


def _json(request):
    try:
        d = json.loads(request.body)
    except (ValueError, RecursionError):
        return None
    return d if isinstance(d, dict) else None


def _can_the(view):
    def _v(request):
        the = bao_mat.doc_the(request.headers.get("X-The", ""), settings.TUOI_THE)
        if the is None:
            return _loi(401, "Cần vào lại đợt kiểm kê.")
        request.dot_id, request.nguoi = the
        if not Dot.objects.filter(pk=request.dot_id, dang_mo=True).exists():
            return _loi(410, HET)
        return view(request)

    return _v


@csrf_exempt
@require_POST
def vao(request):
    if bao_mat.bi_chan(request, "vao", 20):
        return _loi(429, "Nhập sai nhiều lần. Đợi 15 phút rồi thử lại.")
    d = _json(request) or {}
    ma, ten = d.get("ma"), d.get("ten")
    if not isinstance(ma, str) or not isinstance(ten, str) or not ten.strip() or not goi._la(ten, str, 150):
        return _loi(400, "Ghi mã đợt và họ tên người kiểm.")
    ma = "".join(c for c in ma.upper() if c in goi.BANG_CHU)
    dot = Dot.objects.defer("goi").filter(ma=ma).first()
    if dot is None:
        bao_mat.ghi_sai(request, "vao")
        return _loi(404, "Không có đợt kiểm kê với mã này.")
    if not dot.dang_mo:
        return _loi(410, HET)
    ten = " ".join(ten.split())
    return JsonResponse({"the": bao_mat.tao_the(dot, ten), "ten": ten})


@gzip_page
@require_GET
@_can_the
def tai_goi(request):
    dot = Dot.objects.get(pk=request.dot_id)
    return JsonResponse({"dot": {"ten": dot.ten, "kho": dot.goi["kho"]["ten"]}, "hop": dot.goi["hop"]}, json_dumps_params={"ensure_ascii": False})


def _ma_hop_le(e):
    try:
        return isinstance(e, dict) and str(uuid.UUID(e.get("id"))) == e["id"]
    except (ValueError, TypeError, AttributeError):
        return False


@csrf_exempt
@require_POST
@_can_the
def dong_bo(request):
    d = _json(request) or {}
    tu, ds = d.get("tu"), d.get("su_kien")
    if (not goi._la(tu, int) or tu >= 2**31 or not isinstance(ds, list) or len(ds) > settings.SU_KIEN_MOI_LUOT
            or not all(_ma_hop_le(e) for e in ds)):
        return _loi(400, "Yêu cầu không hợp lệ.")
    tu_choi = goi.ghi_su_kien(request.dot_id, request.nguoi, ds)
    moi, con = goi.su_kien_moi(request.dot_id, tu)
    return JsonResponse({"seq": moi[-1]["seq"] if moi else tu, "su_kien": moi, "con": con, "tu_choi": tu_choi,
                         "gio": int(time.time() * 1000)})


@require_GET
def trang(request):
    return render(request, "may.html")


@lru_cache(maxsize=1)
def _sw():
    kk = settings.BASE_DIR / "static" / "kk"
    tep = [*sorted(kk.iterdir()), settings.BASE_DIR / "templates" / "may.html"]
    ban = hashlib.sha256(b"".join(p.read_bytes() for p in tep)).hexdigest()[:12]
    return (kk / "sw.js").read_text(encoding="utf-8").replace('vo-__BAN__"', f'vo-{ban}"')


@require_GET
def sw(request):
    # Phải nằm ở gốc trang để service worker quản được cả "/".
    return HttpResponse(_sw(), content_type="text/javascript; charset=utf-8")


@require_GET
def khoe(request):
    return HttpResponse("ok", content_type="text/plain")
