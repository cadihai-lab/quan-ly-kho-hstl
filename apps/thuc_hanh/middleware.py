"""Chuyển yêu cầu sang kho thử khi người dùng đang thực hành. Đặt CUỐI danh sách MIDDLEWARE.

Nguyên tắc an toàn:
- Người dùng được nạp từ kho thật trước khi chuyển; chỉ chuyển khi tên kho khớp đúng mã người dùng đăng nhập.
- Không có đường lùi: không tìm thấy bảng trong kho thử thì báo lỗi, không đọc sang kho thật.
- Luôn trả về kho thật khi xong yêu cầu (kể cả khi lỗi). Phiên đăng nhập và thông báo lưu ở kho thật vì các
  middleware phía ngoài chỉ ghi sau khi đã trả về.
"""
from datetime import timedelta

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect
from django.utils import timezone

from . import kho_thu
from .models import ThucHanhPhien

KHOA = "thuc_hanh"
LAN_CAP_NHAT = timedelta(minutes=1)


class ThucHanhMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        tt = request.session.get(KHOA)
        if not tt or request.path.startswith("/thuc-hanh/") or request.path.startswith("/static/"):
            return self.get_response(request)
        user = request.user  # nạp từ kho thật trước khi chuyển
        ten = tt.get("schema", "")
        if not user.is_authenticated or ten != kho_thu.ten_schema(user.pk) or not kho_thu.MAU_SCHEMA.match(ten):
            request.session.pop(KHOA, None)
            return self.get_response(request)
        phien = ThucHanhPhien.objects.filter(nguoi_dung_id=user.pk).first()
        het_han = phien is None or timezone.now() - phien.cap_nhat > kho_thu.HET_HAN
        if het_han or not kho_thu.kho_ton_tai(ten):
            kho_thu.xoa_kho(user.pk)
            request.session.pop(KHOA, None)
            messages.info(request, "Phiên thực hành đã kết thúc, dữ liệu thử đã được xóa.")
            return redirect("trang_chu")
        if request.method == "POST" and request.FILES:  # có tệp tải lên: không nhận trong kho thử
            return HttpResponse("Chế độ thực hành không cho tải tệp lên. Bấm Kết thúc thực hành để làm việc thật.",
                                status=400, content_type="text/plain; charset=utf-8")
        if timezone.now() - phien.cap_nhat > LAN_CAP_NHAT:
            ThucHanhPhien.objects.filter(pk=phien.pk).update(cap_nhat=timezone.now())
        from django.db import connection

        with connection.cursor() as c:
            c.execute(f"SET search_path TO {connection.ops.quote_name(ten)}")
        from apps.tai_khoan.phan_quyen import xoa_bo_nho_quyen

        xoa_bo_nho_quyen(request)  # phân công đã đọc ở kho thật không dùng cho kho thử
        try:
            return self.get_response(request)
        finally:
            kho_thu.ve_kho_that()
