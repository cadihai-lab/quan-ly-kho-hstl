#!/usr/bin/env bash
# Chạy trong job Cloud Run kho-hstl-phuc-hoi (deploy/google/trien_khai.ps1 -Buoc ChuyenDuLieu):
# nạp bản sao lưu của máy chủ cũ (do sao_luu.ps1 / sao_luu.sh tạo) vào Cloud SQL và Cloud Storage.
#   /mnt/chuyen/ban_sao   kho tạm chứa csdl.dump, media.tar.gz, SHA256SUMS (chỉ đọc)
#   /mnt/tep              kho tệp đính kèm của ứng dụng (GS_BUCKET_NAME)
# Chỉ nạp khi CSDL còn trống, để không ghi đè dữ liệu đang dùng.
set -euo pipefail
cd /mnt/chuyen/ban_sao
echo "1. Kiểm tra mã băm"
sha256sum -c --ignore-missing SHA256SUMS
export PGPASSWORD="$DB_PASSWORD"
SO_BANG=$(psql -h "$DB_HOST" -U "$DB_USER" -d "$DB_NAME" -Atc \
  "select count(*) from information_schema.tables where table_schema='public'")
if [ "$SO_BANG" != "0" ]; then
  echo "CSDL đã có $SO_BANG bảng. Dừng để không nạp đè."; exit 1
fi
echo "2. Nạp CSDL"
pg_restore -h "$DB_HOST" -U "$DB_USER" -d "$DB_NAME" --no-owner --no-acl --exit-on-error csdl.dump
if [ -f media.tar.gz ]; then
  echo "3. Chép tệp đính kèm"
  mkdir -p /tmp/giai_nen && tar -C /tmp/giai_nen -xzf media.tar.gz
  rm -rf /tmp/giai_nen/media/nhap_tam
  cp -r /tmp/giai_nen/media/. /mnt/tep/
  echo "   Đã chép $(find /tmp/giai_nen/media -type f | wc -l) tệp"
fi
cd /app
echo "4. Cập nhật cấu trúc CSDL và kiểm tra toàn vẹn nhật ký"
python manage.py migrate --noinput
python manage.py kiem_tra_nhat_ky
echo "PHUC_HOI_XONG"
