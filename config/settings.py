"""Cấu hình hệ thống quản lý kho lưu trữ HSTL.

Mọi giá trị phụ thuộc môi trường đọc từ biến môi trường (xem .env.example).
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _doc_file_env(path: Path) -> None:
    """Nạp tệp .env đơn giản (KHOA=GIA_TRI) nếu có, không ghi đè biến đã đặt."""
    if not path.exists():
        return
    for dong in path.read_text(encoding="utf-8").splitlines():
        dong = dong.strip()
        if not dong or dong.startswith("#") or "=" not in dong:
            continue
        khoa, gia_tri = dong.split("=", 1)
        os.environ.setdefault(khoa.strip(), gia_tri.strip())


_doc_file_env(BASE_DIR / ".env")


def env(khoa, mac_dinh=None, bat_buoc=False):
    gia_tri = os.environ.get(khoa, mac_dinh)
    if bat_buoc and not gia_tri:
        raise ImproperlyConfigured(f"Thiếu biến môi trường {khoa}")
    return gia_tri


DEBUG = env("DJANGO_DEBUG", "0") == "1"
SECRET_KEY = env("DJANGO_SECRET_KEY", "chi-dung-khi-phat-trien" if DEBUG else None, bat_buoc=True)
ALLOWED_HOSTS = [h.strip() for h in env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
# Địa chỉ gốc (https://tên-miền) người dùng gõ khi ứng dụng chạy sau Firebase Hosting: trình duyệt gửi Origin là
# tên miền Firebase còn máy chủ nhận Host của Cloud Run, nên phải khai báo để form không bị chặn CSRF.
CSRF_TRUSTED_ORIGINS = [h.strip() for h in env("CSRF_TRUSTED_ORIGINS", "").split(",") if h.strip()]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.to_chuc",
    "apps.tai_khoan",
    "apps.nhat_ky",
    "apps.danh_muc",
    "apps.kho",
    "apps.ho_so",
    "apps.khai_thac",
    "apps.xet_huy",
    "apps.kiem_ke",
    "apps.dieu_chuyen",
    "apps.bao_cao",
    "apps.tro_ly",
    "apps.thuc_hanh",
    "apps.xoa_du_lieu",
    "apps.sao_luu",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    *(["whitenoise.middleware.WhiteNoiseMiddleware"] if os.environ.get("SU_DUNG_WHITENOISE") == "1" else []),
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.nhat_ky.middleware.NguCanhYeuCauMiddleware",
    "apps.tai_khoan.middleware.BatBuocDoiMatKhauMiddleware",
    "apps.tai_khoan.phuong_thuc.PhuongThucKhongHopLeMiddleware",
    "apps.thuc_hanh.middleware.ThucHanhMiddleware",  # phải ở cuối: chuyển sang kho thử rồi trả về kho thật
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.tai_khoan.context_processors.quyen_nguoi_dung",
                "apps.tai_khoan.quay_lai.quay_lai",
                "apps.thuc_hanh.context_processors.thuc_hanh",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("DB_NAME", "kho_hstl"),
        "USER": env("DB_USER", "kho_hstl_app"),
        "PASSWORD": env("DB_PASSWORD", ""),
        "HOST": env("DB_HOST", "127.0.0.1"),
        "PORT": env("DB_PORT", "5432"),
        "ATOMIC_REQUESTS": True,
        # Giữ kết nối CSDL giữa các yêu cầu thay vì mở mới mỗi lần (mở kết nối tới Supabase qua TLS mất hàng chục ms
        # trên máy Render free). 0 = đóng sau mỗi yêu cầu như trước. Kiểm tra kết nối còn sống trước khi dùng lại.
        "CONN_MAX_AGE": int(env("DB_CONN_MAX_AGE", "60")),
        "CONN_HEALTH_CHECKS": True,
    }
}

# Chạy trên Render + Supabase (docs/TRIEN_KHAI_RENDER.md): DATABASE_URL dạng
# postgresql://user:mat_khau@host:5432/postgres thay cho các biến DB_*; DB_SSLMODE=require khi CSDL ở xa.
DATABASE_URL = env("DATABASE_URL", "")
if DATABASE_URL:
    from urllib.parse import unquote, urlsplit

    _u = urlsplit(DATABASE_URL)
    DATABASES["default"].update({
        "NAME": _u.path.lstrip("/") or "postgres",
        "USER": unquote(_u.username or ""),
        "PASSWORD": unquote(_u.password or ""),
        "HOST": _u.hostname or "",
        "PORT": str(_u.port or 5432),
    })
if env("DB_SSLMODE", ""):
    DATABASES["default"]["OPTIONS"] = {"sslmode": env("DB_SSLMODE")}

AUTH_USER_MODEL = "tai_khoan.NguoiDung"
LOGIN_URL = "dang_nhap"
LOGIN_REDIRECT_URL = "trang_chu"
LOGOUT_REDIRECT_URL = "dang_nhap"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "vi"
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = Path(env("STATIC_ROOT", str(BASE_DIR / "staticfiles")))
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(BASE_DIR / "media")))
# Bản sao lưu: cùng tên biến với scripts/sao_luu.ps1, sao_luu.sh. SAO_LUU_DICH_2 là nơi thứ hai (ổ khác, ổ mạng).
SAO_LUU_DIR = Path(env("SAO_LUU_DIR") or BASE_DIR / "sao_luu")
SAO_LUU_DICH_2 = env("SAO_LUU_DICH_2") or None

# Chạy trên Google Cloud (Cloud Run + Firebase Hosting), xem docs/TRIEN_KHAI_FIREBASE.md.
# GS_BUCKET_NAME: tệp đính kèm (bản quét) lưu vào Cloud Storage thay cho thư mục MEDIA_ROOT, vì ổ đĩa của Cloud Run
# mất khi máy khởi động lại. Không khai báo thì giữ nguyên cách cũ (máy chủ tại chi nhánh).
GS_BUCKET_NAME = env("GS_BUCKET_NAME", "")
if GS_BUCKET_NAME:
    STORAGES = {
        "default": {"BACKEND": "storages.backends.gcloud.GoogleCloudStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
    GS_DEFAULT_ACL = None  # kho chỉ đọc qua ứng dụng (kiểm tra quyền), không công khai
    GS_FILE_OVERWRITE = False

# Kho tệp kiểu S3 (Supabase Storage, Cloudflare R2...): S3_BUCKET cùng S3_ENDPOINT_URL, S3_REGION, S3_ACCESS_KEY_ID,
# S3_SECRET_ACCESS_KEY. Kho để riêng tư; ứng dụng đọc tệp qua khóa truy cập sau khi kiểm tra quyền người dùng.
S3_BUCKET = env("S3_BUCKET", "")
if S3_BUCKET:
    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "bucket_name": S3_BUCKET,
                "endpoint_url": env("S3_ENDPOINT_URL", bat_buoc=True),
                "region_name": env("S3_REGION", ""),
                "access_key": env("S3_ACCESS_KEY_ID", bat_buoc=True),
                "secret_key": env("S3_SECRET_ACCESS_KEY", bat_buoc=True),
                "addressing_style": "path",
                "signature_version": "s3v4",
                "default_acl": None,
                "file_overwrite": False,
            },
        },
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }

# Khi WhiteNoise phục vụ tệp tĩnh (Render): tên tệp kèm mã băm nội dung (app.3f2a….css) và bản nén gzip/brotli, nên
# trình duyệt giữ tệp một năm, không hỏi lại máy chủ mỗi lần chuyển trang; sửa tệp thì tên đổi, trình duyệt tải bản
# mới. Máy chủ tại chi nhánh (Caddy) giữ cách cũ.
if os.environ.get("SU_DUNG_WHITENOISE") == "1":
    STORAGES = {
        **(globals().get("STORAGES") or {"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"}}),
        "staticfiles": {"BACKEND": "config.tep_tinh.KhoTepTinh"},
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Bảo mật phiên đăng nhập
PHUT_HET_PHIEN = int(env("PHUT_HET_PHIEN", "30"))
SESSION_COOKIE_AGE = PHUT_HET_PHIEN * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
CSRF_FAILURE_VIEW = "apps.tai_khoan.views.loi_csrf"
SECURE_CONTENT_TYPE_NOSNIFF = True
# Firebase Hosting chỉ chuyển tiếp cookie tên "__session" sang Cloud Run, các cookie khác bị bỏ: khi chạy sau Firebase,
# đặt SESSION_COOKIE_NAME=__session và CSRF_USE_SESSIONS=1 (mã chống giả mạo lưu trong phiên thay cho cookie riêng).
SESSION_COOKIE_NAME = env("SESSION_COOKIE_NAME", "sessionid")
CSRF_USE_SESSIONS = env("CSRF_USE_SESSIONS", "0") == "1"
# Số proxy tin cậy phía trước ứng dụng ghi địa chỉ máy khách vào X-Forwarded-For (Cloud Run, Firebase Hosting).
# 0 = chỉ tin REMOTE_ADDR (máy chủ tại chi nhánh: Waitress đã lấy IP thật từ Caddy).
SO_PROXY_TIN_CAY = int(env("SO_PROXY_TIN_CAY", "0"))
X_FRAME_OPTIONS = "DENY"

# Khóa tài khoản khi đăng nhập sai nhiều lần
SO_LAN_SAI_TOI_DA = int(env("SO_LAN_SAI_TOI_DA", "5"))
PHUT_KHOA_TAI_KHOAN = int(env("PHUT_KHOA_TAI_KHOAN", "15"))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
}

# Thời hạn bảo quản có thời hạn: từ 2 đến 70 năm (QĐ 424/QyĐ-HĐTV-VP Điều 9)
THOI_HAN_NAM_TOI_THIEU = int(env("THOI_HAN_NAM_TOI_THIEU", "2"))
THOI_HAN_NAM_TOI_DA = int(env("THOI_HAN_NAM_TOI_DA", "70"))
# Giới hạn tệp tải lên (MB)
# Xét hủy (giai đoạn 5). Hồ sơ kết thúc năm Y, thời hạn N năm được đưa vào danh sách hết hạn từ năm
# Y + N + HO_SO_HET_HAN_CONG_THEM_NAM (chi nhánh xác nhận 02/12/2026: đủ trọn N năm sau năm kết thúc -> 1).
HO_SO_HET_HAN_CONG_THEM_NAM = int(env("HO_SO_HET_HAN_CONG_THEM_NAM", "1"))
# QĐ 424 Đ18 k4: hủy chậm nhất 15 ngày kể từ ngày có quyết định; k5b: hồ sơ hủy lưu ít nhất 20 năm.
HUY_HAN_THUC_HIEN_NGAY = int(env("HUY_HAN_THUC_HIEN_NGAY", "15"))
HUY_LUU_HO_SO_NAM = int(env("HUY_LUU_HO_SO_NAM", "20"))

TEP_TAI_LEN_TOI_DA_MB = int(env("TEP_TAI_LEN_TOI_DA_MB", "20"))
DATA_UPLOAD_MAX_MEMORY_SIZE = TEP_TAI_LEN_TOI_DA_MB * 1024 * 1024
# Trang xác nhận nhập kho có một ô nơi đặt cho mỗi hồ sơ; mặc định Django chỉ nhận 1000 ô nên đợt lớn bị lỗi 400.
DATA_UPLOAD_MAX_NUMBER_FIELDS = 20000

# Lập phiếu yêu cầu, lập hồ sơ không cần tài khoản: chỉ mở cho máy trong mạng nội bộ. Tra cứu hồ sơ phải đăng nhập
# (chi nhánh yêu cầu 29/12/2026). MANG_NOI_BO: các dải địa chỉ, cách nhau dấu phẩy. Waitress lấy IP thật của máy khách từ Caddy.
MANG_NOI_BO = [m.strip() for m in env(
    "MANG_NOI_BO", "10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,127.0.0.0/8,::1/128").split(",") if m.strip()]
# Số phiếu tối đa một máy được lập không đăng nhập trong 60 phút.
PHIEU_KHONG_DANG_NHAP_MOI_GIO = int(env("PHIEU_KHONG_DANG_NHAP_MOI_GIO", "3"))
# Số hồ sơ tối đa một máy được mở không đăng nhập trong 60 phút (phòng lập hồ sơ, M01–M03).
LAP_HO_SO_KHONG_DANG_NHAP_MOI_GIO = int(env("LAP_HO_SO_KHONG_DANG_NHAP_MOI_GIO", "20"))
# Số kết quả tối đa mỗi lần tra cứu toàn chi nhánh.
TRA_CUU_CONG_KHAI_TOI_DA = int(env("TRA_CUU_CONG_KHAI_TOI_DA", "100"))

# Trợ lý lưu trữ: thư mục mô hình nhận giọng nói tiếng Việt Vosk (chạy offline trên máy chủ).
# Không có thư mục này hoặc chưa cài gói vosk thì khung chat ẩn nút micro, các chức năng khác vẫn chạy.
TRO_LY_MO_HINH_GIONG = env("TRO_LY_MO_HINH_GIONG", str(BASE_DIR / "giong" / "vosk-model-vn-0.4"))
