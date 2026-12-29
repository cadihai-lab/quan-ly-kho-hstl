"""Cấu hình trang kiểm kê trên điện thoại. Mọi bí mật đọc từ biến môi trường (docs/KIEM_KE_DIEN_THOAI.md)."""
import os
from pathlib import Path
from urllib.parse import unquote, urlsplit

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
GOC_REPO = BASE_DIR.parent
DEBUG = os.environ.get("KK_DEBUG") == "1"

SECRET_KEY = os.environ.get("KK_SECRET_KEY") or ("chi-dung-khi-phat-trien" if DEBUG else "")
MAT_KHAU_QUAN_LY = os.environ.get("KK_MAT_KHAU_QUAN_LY") or ("quan-ly-thu-nghiem" if DEBUG else "")
if not SECRET_KEY:
    raise ImproperlyConfigured("Thiếu biến môi trường KK_SECRET_KEY")
if len(MAT_KHAU_QUAN_LY) < 12:
    raise ImproperlyConfigured("KK_MAT_KHAU_QUAN_LY phải có ít nhất 12 ký tự")

ALLOWED_HOSTS = ["*"] if DEBUG else os.environ.get("KK_ALLOWED_HOSTS", ".onrender.com").split(",")
INSTALLED_APPS = ["django.contrib.messages", "django.contrib.staticfiles", "kkdt"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "kkdt.bao_mat.TieuDeMiddleware",
]
ROOT_URLCONF = "kkdt.urls"
WSGI_APPLICATION = "kkdt.wsgi.application"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [BASE_DIR / "templates"],
    "OPTIONS": {"context_processors": ["django.template.context_processors.request",
                                       "django.contrib.messages.context_processors.messages"]}}]

_u = urlsplit(os.environ.get("KK_DATABASE_URL", "") or "postgresql://postgres@127.0.0.1:5432/kiem_ke")
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql", "NAME": _u.path.lstrip("/") or "postgres",
    "USER": unquote(_u.username or ""), "PASSWORD": unquote(_u.password or ""), "HOST": _u.hostname or "",
    "PORT": str(_u.port or 5432), "CONN_MAX_AGE": 60, "CONN_HEALTH_CHECKS": True,
    "OPTIONS": {} if DEBUG else {"sslmode": "require"}}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
SESSION_COOKIE_AGE = 8 * 3600
SESSION_COOKIE_HTTPONLY = True
MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"
SECURE_CONTENT_TYPE_NOSNIFF = True
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [r"^khoe/$"]
    SECURE_HSTS_SECONDS = 30 * 24 * 3600
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True

DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
TEP_TOI_DA = 30 * 1024 * 1024
SU_KIEN_MOI_TRANG = 1000
SU_KIEN_MOI_LUOT = 500
TUOI_THE = 30 * 24 * 3600

LANGUAGE_CODE = "vi"
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static", ("jsqr", GOC_REPO / "static" / "vendor" / "jsqr"),
                    ("img", GOC_REPO / "static" / "img")]
WHITENOISE_USE_FINDERS = DEBUG
WHITENOISE_MIMETYPES = {".webmanifest": "application/manifest+json"}
WHITENOISE_MAX_AGE = 0  # tên tệp không kèm mã băm; service worker giữ bản dùng khi mất sóng
