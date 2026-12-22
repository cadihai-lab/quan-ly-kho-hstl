"""Chạy ứng dụng bằng Waitress (dùng thật trên Windows; Linux dùng được nhưng khuyến nghị Gunicorn).

Waitress chỉ nghe ở 127.0.0.1; HTTPS và truy cập từ máy khác đi qua Caddy (deploy/windows/Caddyfile).
Waitress tin tiêu đề X-Forwarded-For/Proto chỉ khi đến từ 127.0.0.1, nên nhật ký ghi đúng IP người dùng
và Django biết yêu cầu đến qua HTTPS.

Cách dùng: python scripts/chay_ung_dung.py
  CONG            cổng đầu tiên, mặc định 8000
  SO_LUONG_LUONG  số luồng mỗi tiến trình, mặc định 8
  SO_TIEN_TRINH   số tiến trình, mặc định 1. Đặt 4 (máy 4 nhân trở lên) khi có nhiều người dùng cùng lúc:
                  chạy các cổng CONG, CONG+1, ..., Caddy chia đều yêu cầu cho các cổng này.
                  Một tiến trình Python chỉ dùng được khoảng một nhân CPU, nên nhiều tiến trình nhanh hơn
                  nhiều luồng. Tiến trình con nào dừng bất thường thì được chạy lại; tắt tiến trình chính
                  (dừng tác vụ KhoHSTL-UngDung) thì các tiến trình con tự tắt theo.
"""
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

THU_MUC_DU_AN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(THU_MUC_DU_AN))
os.chdir(THU_MUC_DU_AN)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
# Chạy bằng Task Scheduler trên Windows, đầu ra có thể dùng bảng mã cp1252: in tiếng Việt không được làm dừng ứng dụng.
for _luong in (sys.stdout, sys.stderr):
    if _luong is not None and hasattr(_luong, "reconfigure"):
        _luong.reconfigure(encoding="utf-8", errors="replace")


def _theo_doi_tien_trinh_chinh():
    # Tiến trình con giữ đầu đọc của một ống (stdin) do tiến trình chính mở. Tiến trình chính tắt (kể cả bị
    # Task Scheduler dừng ngang) thì ống đóng, read() trả về và tiến trình con tự thoát, không để lại cổng bị chiếm.
    try:
        sys.stdin.buffer.read()
    finally:
        os._exit(0)


def _chay_nhieu(so, cong_dau):
    con = {}

    def khoi_dong(cong):
        env = dict(os.environ, CONG=str(cong), SO_TIEN_TRINH="1", KHO_HSTL_TIEN_TRINH_CON="1")
        return subprocess.Popen([sys.executable, str(Path(__file__).resolve())], env=env, stdin=subprocess.PIPE)

    for i in range(so):
        con[cong_dau + i] = khoi_dong(cong_dau + i)
    print(f"Đã chạy {so} tiến trình, cổng {cong_dau}-{cong_dau + so - 1}", flush=True)
    try:
        while True:
            time.sleep(5)
            for cong, p in list(con.items()):
                if p.poll() is not None:
                    print(f"Tiến trình cổng {cong} dừng (mã {p.returncode}), chạy lại", flush=True)
                    time.sleep(2)
                    con[cong] = khoi_dong(cong)
    finally:
        for p in con.values():
            p.terminate()


def main():
    if os.environ.get("K_SERVICE") or os.environ.get("RENDER"):
        from waitress import serve

        from config.wsgi import application
        # Cloud Run (K_SERVICE) hoặc Render (RENDER): nghe cổng $PORT trên mọi giao diện. Chỉ tin X-Forwarded-Proto
        # của proxy nhà cung cấp để Django biết yêu cầu đến qua HTTPS; IP máy khách do Django đọc từ X-Forwarded-For
        # (SO_PROXY_TIN_CAY trong settings).
        serve(application, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")),
              threads=int(os.environ.get("SO_LUONG_LUONG", "8")),
              trusted_proxy="*", trusted_proxy_headers={"x-forwarded-proto"},
              clear_untrusted_proxy_headers=False, ident="kho-hstl")
        return

    import config.settings  # noqa: F401  nạp .env vào os.environ (SO_TIEN_TRINH, CONG... đặt trong .env)

    cong = int(os.environ.get("CONG", "8000"))
    so = int(os.environ.get("SO_TIEN_TRINH", "1"))
    if so > 1:
        _chay_nhieu(so, cong)
        return
    if os.environ.get("KHO_HSTL_TIEN_TRINH_CON") == "1":
        threading.Thread(target=_theo_doi_tien_trinh_chinh, daemon=True).start()

    from waitress import serve

    from config.wsgi import application
    serve(application, host="127.0.0.1", port=cong,
          threads=int(os.environ.get("SO_LUONG_LUONG", "8")),
          trusted_proxy="127.0.0.1", trusted_proxy_count=1,
          trusted_proxy_headers={"x-forwarded-for", "x-forwarded-proto"},
          clear_untrusted_proxy_headers=True, ident="kho-hstl")


if __name__ == "__main__":
    main()
