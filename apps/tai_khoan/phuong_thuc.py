"""Trang báo khi mở thẳng (GET) một địa chỉ chỉ nhận thao tác gửi biểu mẫu (POST).

Hay gặp nhất: phiên làm việc hết hạn, người dùng bấm "Tải lên" hoặc "Lưu", đăng nhập lại rồi bị đưa về đúng địa chỉ
vừa gửi. Django trả lời 405 với nội dung rỗng nên trình duyệt hiện trang trắng "trang này không hoạt động".
"""
from django.http import HttpResponseNotAllowed
from django.shortcuts import render
from django.urls import Resolver404, resolve


def trang_cha(duong_dan):
    """Địa chỉ gần nhất phía trên có trong ứng dụng: /xet-huy/1/tep/ -> /xet-huy/1/."""
    phan = duong_dan.strip("/").split("/")[:-1]
    while phan:
        url = "/" + "/".join(phan) + "/"
        try:
            resolve(url)
            return url
        except Resolver404:
            phan.pop()
    return "/"


class PhuongThucKhongHopLeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.method != "GET" or not isinstance(response, HttpResponseNotAllowed) or response.content:
            return response
        trang = render(request, "405.html", {"trang_cha": trang_cha(request.path_info)}, status=405)
        trang["Allow"] = response["Allow"]
        return trang
