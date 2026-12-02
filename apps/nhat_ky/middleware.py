"""Lưu người dùng và địa chỉ IP của yêu cầu hiện tại để nhật ký tự ghi nhận."""
import contextvars

_yeu_cau_hien_tai = contextvars.ContextVar("yeu_cau_hien_tai", default=None)


def lay_ip(request):
    # Chỉ tin REMOTE_ADDR. Nếu đặt sau Nginx, cấu hình Nginx ghi đè REMOTE_ADDR (xem README).
    return request.META.get("REMOTE_ADDR") if request is not None else None


def yeu_cau_hien_tai():
    return _yeu_cau_hien_tai.get()


class NguCanhYeuCauMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = _yeu_cau_hien_tai.set(request)
        try:
            return self.get_response(request)
        finally:
            _yeu_cau_hien_tai.reset(token)
