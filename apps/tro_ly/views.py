"""Điểm vào của Trợ lý lưu trữ: nhận câu hỏi (POST JSON), trả câu trả lời (JSON).

Chỉ đọc, trừ `xep`: lưu nơi đặt hồ sơ sau khi người dùng bấm Xác nhận (xem xep_cho.py)."""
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


@require_POST
def nghe(request):
    """Nhận âm thanh (PCM s16le, mono, 16 kHz) và trả về câu chữ nhận được. Không lưu âm thanh."""
    from . import giong

    if not request.user.is_authenticated:
        return JsonResponse({"loi": "Phiên đăng nhập đã hết, vui lòng đăng nhập lại."}, status=401)
    if not giong.san_sang():
        return JsonResponse({"loi": "Máy chủ chưa cài bộ nhận giọng nói."}, status=503)
    du_lieu = request.body
    if not du_lieu or len(du_lieu) > giong.BYTE_TOI_DA or len(du_lieu) % 2:
        return JsonResponse({"loi": f"Đoạn ghi âm không hợp lệ hoặc dài quá {giong.GIAY_TOI_DA} giây."}, status=400)
    if _qua_gioi_han(request.user):
        return JsonResponse({"loi": "Anh/chị hỏi nhanh quá, đợi một phút rồi hỏi tiếp nhé."}, status=429)
    cau = giong.nhan_dang(du_lieu)
    log.info("tro_ly nghe %d byte", len(du_lieu))
    return JsonResponse({"cau": cau})


@require_POST
def xep(request):
    """Người dùng bấm Xác nhận xếp hồ sơ: nhận mã xác nhận đã ký, lưu qua dịch vụ kho."""
    from . import xep_cho

    if not request.user.is_authenticated:
        return JsonResponse({"loi": "Phiên đăng nhập đã hết, vui lòng đăng nhập lại."}, status=401)
    try:
        ma = str(json.loads(request.body or b"{}").get("ma", ""))
    except (ValueError, AttributeError):
        return JsonResponse({"loi": "Dữ liệu gửi lên không hợp lệ."}, status=400)
    if not ma or len(ma) > 500:
        return JsonResponse({"loi": "Thiếu mã xác nhận."}, status=400)
    if _qua_gioi_han(request.user):
        return JsonResponse({"loi": "Anh/chị thao tác nhanh quá, đợi một phút rồi thử lại."}, status=429)
    kq = xep_cho.xac_nhan(request.user, ma)
    log.info("tro_ly xep %s", kq["loai"])
    return JsonResponse(kq)
