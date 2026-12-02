from django.shortcuts import redirect
from django.urls import reverse


class BatBuocDoiMatKhauMiddleware:
    """Người dùng có mật khẩu tạm phải đổi mật khẩu trước khi dùng chức năng khác."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and user.bat_buoc_doi_mat_khau:
            cho_phep = {reverse("doi_mat_khau"), reverse("dang_xuat")}
            if request.path not in cho_phep and not request.path.startswith("/static/"):
                return redirect("doi_mat_khau")
        return self.get_response(request)
