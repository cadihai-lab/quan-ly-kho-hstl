"""Điểm vào của Trợ lý lưu trữ: nhận câu hỏi (POST JSON), trả câu trả lời (JSON). Chỉ đọc."""
import json
import logging
import re

from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from . import tra_loi as tl

log = logging.getLogger("apps.tro_ly")
GIOI_HAN_PHUT = 30
DAI_TOI_DA = 300
_MA = re.compile(r"[A-Za-z0-9]+(?:[-./][A-Za-z0-9]+)+")


def _qua_gioi_han(user):
    khoa = f"tro_ly:{user.pk}"
    if cache.add(khoa, 1, 60):
        return False
    try:
        return cache.incr(khoa) > GIOI_HAN_PHUT
    except ValueError:  # khóa vừa hết hạn giữa hai lệnh
        cache.set(khoa, 1, 60)
        return False


@require_POST
def hoi(request):
    if not request.user.is_authenticated:
        return JsonResponse({"loi": "Phiên đăng nhập đã hết, vui lòng đăng nhập lại."}, status=401)
    try:
        cau = str(json.loads(request.body or b"{}").get("cau", ""))
    except (ValueError, AttributeError):
        return JsonResponse({"loi": "Dữ liệu gửi lên không hợp lệ."}, status=400)
    if len(cau) > DAI_TOI_DA:
        return JsonResponse({"loi": f"Câu hỏi dài tối đa {DAI_TOI_DA} ký tự."}, status=400)
    if _qua_gioi_han(request.user):
        return JsonResponse({"loi": "Anh/chị hỏi nhanh quá, đợi một phút rồi hỏi tiếp nhé."}, status=429)
    kq = tl.tra_loi(request.user, cau) if cau.strip() else tl.chao(request.user)
    # Chỉ ghi câu chưa hiểu (đã che mã) để bổ sung mẫu câu; không lưu nội dung các câu khác.
    if kq["loai"] == "khong_hieu":
        log.warning("tro_ly khong_hieu: %s", _MA.sub("<ma>", cau)[:DAI_TOI_DA])
    else:
        log.info("tro_ly %s", kq["loai"])
    return JsonResponse(kq)
