"""Lưu người dùng và địa chỉ IP của yêu cầu hiện tại để nhật ký tự ghi nhận."""
import contextvars
import os

_GHI_XFF = os.environ.get("GHI_XFF") == "1"
_yeu_cau_hien_tai = contextvars.ContextVar("yeu_cau_hien_tai", default=None)


def lay_ip(request):
    """Địa chỉ IP máy khách.

    Mặc định chỉ tin REMOTE_ADDR (Waitress đã lấy IP thật từ Caddy). Khi chạy trên Cloud Run, REMOTE_ADDR là máy của
    Google; SO_PROXY_TIN_CAY = N thì lấy địa chỉ thứ N tính từ bên phải của X-Forwarded-For. Các địa chỉ bên trái hơn
    do máy khách tự ghi nên không tin.
    """
    if request is None:
        return None
    from django.conf import settings

    n = getattr(settings, "SO_PROXY_TIN_CAY", 0)
    if n > 0:
        cac_ip = [x.strip() for x in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if x.strip()]
        if len(cac_ip) >= n:
            return cac_ip[-n]
        return None
    return request.META.get("REMOTE_ADDR")


def yeu_cau_hien_tai():
    return _yeu_cau_hien_tai.get()


class NguCanhYeuCauMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if _GHI_XFF:
            # Chỉ bật tạm (GHI_XFF=1) khi cài trên Cloud Run để xác định SO_PROXY_TIN_CAY.
            print(f"GHI_XFF remote={request.META.get('REMOTE_ADDR')} xff={request.META.get('HTTP_X_FORWARDED_FOR')}",
                  flush=True)
        token = _yeu_cau_hien_tai.set(request)
        try:
            return self.get_response(request)
        finally:
            _yeu_cau_hien_tai.reset(token)
