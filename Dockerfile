# Ảnh chạy Kho HSTL trên Cloud Run (xem docs/TRIEN_KHAI_FIREBASE.md). Máy chủ tại chi nhánh không dùng tệp này.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# postgresql-client: pg_restore/psql cho lệnh chuyển dữ liệu từ máy chủ cũ (job kho-hstl-phuc-hoi)
RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-client curl unzip \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-cloud.txt ./
RUN pip install --no-cache-dir -r requirements-cloud.txt

# Mô hình nhận giọng nói tiếng Việt (Vosk, Apache 2.0). Tải không được thì vẫn build, trợ lý chỉ ẩn nút micro.
ARG TAI_MO_HINH_GIONG=1
RUN if [ "$TAI_MO_HINH_GIONG" = "1" ]; then \
      mkdir -p giong && (curl -fsSL https://alphacephei.com/vosk/models/vosk-model-vn-0.4.zip -o /tmp/m.zip \
      && unzip -q /tmp/m.zip -d giong && rm /tmp/m.zip || echo "Không tải được mô hình giọng nói"); \
    fi

COPY . .
RUN useradd --create-home app && mkdir -p /app/media && chown app /app/media
USER app

CMD ["python", "scripts/chay_ung_dung.py"]
