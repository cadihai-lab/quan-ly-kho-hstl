"""Nhận giọng nói tiếng Việt cho Trợ lý lưu trữ bằng Vosk, chạy ngay trên máy chủ (không gửi âm thanh ra ngoài).

Trình duyệt ghi âm, đổi sang PCM 16 bit, mono, 16 kHz rồi gửi lên; ở đây trả về câu chữ nhận được.
Mô hình nạp một lần khi có người dùng micro lần đầu (vài giây) và giữ trong bộ nhớ cho các lần sau.
Âm thanh không được lưu.
"""
import importlib.util
import json
import os
import threading

from django.conf import settings

TAN_SO = 16000
GIAY_TOI_DA = 15
BYTE_TOI_DA = TAN_SO * 2 * GIAY_TOI_DA

_khoa = threading.Lock()
_mo_hinh = None


def san_sang():
    duong = getattr(settings, "TRO_LY_MO_HINH_GIONG", "")
    return bool(duong) and os.path.isdir(duong) and importlib.util.find_spec("vosk") is not None


def _nap():
    global _mo_hinh
    if _mo_hinh is None:
        with _khoa:
            if _mo_hinh is None:
                import vosk

                vosk.SetLogLevel(-1)
                _mo_hinh = vosk.Model(settings.TRO_LY_MO_HINH_GIONG)
    return _mo_hinh


def nhan_dang(pcm):
    """pcm: bytes PCM s16le mono 16 kHz. Trả về câu chữ (có thể rỗng)."""
    import vosk

    rec = vosk.KaldiRecognizer(_nap(), TAN_SO)
    rec.AcceptWaveform(bytes(pcm))
    return json.loads(rec.FinalResult()).get("text", "").strip()
