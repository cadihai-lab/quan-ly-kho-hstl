"""Tiêu đề bảo mật, chặn thử sai, thẻ vào đợt của điện thoại."""
import hashlib
import os

from django.core import signing
from django.core.cache import cache

CSP = ("default-src 'self'; img-src 'self' data:; media-src 'self' blob:; style-src 'self'; script-src 'self'; "
       "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


class TieuDeMiddleware:
    def __init__(self, tiep):
        self.tiep = tiep

    def __call__(self, request):
        r = self.tiep(request)
        r["Content-Security-Policy"] = CSP
        r["X-Robots-Tag"] = "noindex, nofollow"
        r["Referrer-Policy"] = "same-origin"
        r["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=()"
        if not request.path.startswith("/static/"):
            r["Cache-Control"] = "no-store"
        return r


def _khoa(request, viec):
    # Trên Render mọi yêu cầu đi qua Cloudflare, nơi ghi đè CF-Connecting-IP nên người gửi không giả được.
    ip = (request.headers.get("CF-Connecting-IP") if os.environ.get("RENDER") else "") or request.META["REMOTE_ADDR"]
    return f"sai:{viec}:{hashlib.sha256(ip.encode()).hexdigest()[:32]}"


def bi_chan(request, viec, toi_da):
    return cache.get(_khoa(request, viec), 0) >= toi_da


def ghi_sai(request, viec, giay=900):
    khoa = _khoa(request, viec)
    if not cache.add(khoa, 1, giay):
        try:
            cache.incr(khoa)
        except ValueError:
            cache.set(khoa, 1, giay)


def tao_the(dot, ten):
    return signing.dumps({"d": dot.pk, "t": ten}, salt="the-dien-thoai")


def doc_the(the, tuoi):
    try:
        d = signing.loads(the, salt="the-dien-thoai", max_age=tuoi)
        return d["d"], d["t"]
    except (signing.BadSignature, KeyError, TypeError):
        return None
