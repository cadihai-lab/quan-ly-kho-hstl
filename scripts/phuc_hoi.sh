#!/usr/bin/env bash
# Phục hồi từ một thư mục sao lưu do sao_luu.sh tạo ra.
#
# Cách dùng: scripts/phuc_hoi.sh <thư_mục_sao_lưu> <tên_csdl_đích> [--media <thư_mục_đích>]
#
# - Kiểm tra mã băm SHA256SUMS trước.
# - Tạo CSDL đích MỚI (không ghi đè CSDL đang chạy). Nếu CSDL đích đã tồn tại thì dừng.
#   Sau khi kiểm tra xong, quản trị viên tự đổi cấu hình DB_NAME sang CSDL mới.
# - Phục hồi xong thì chạy kiểm tra chuỗi băm nhật ký trên CSDL mới.
# Cần quyền tạo CSDL (biến PG_ADMIN_USER, mặc định postgres) cho bước createdb.
set -euo pipefail

[[ $# -ge 2 ]] || { echo "Cách dùng: $0 <thư_mục_sao_lưu> <tên_csdl_đích> [--media <thư_mục_đích>]"; exit 2; }
NGUON="$1"; CSDL_DICH="$2"; shift 2
MEDIA_DICH=""
if [[ "${1:-}" == "--media" ]]; then MEDIA_DICH="${2:?thiếu thư mục media đích}"; fi

THU_MUC_DU_AN="$(cd "$(dirname "$0")/.." && pwd)"
if [[ -f "$THU_MUC_DU_AN/.env" ]]; then
  set -a; # shellcheck disable=SC1091
  source <(grep -E '^[A-Z_][A-Z0-9_]*=' "$THU_MUC_DU_AN/.env"); set +a
fi
: "${DB_USER:=kho_hstl_app}" "${DB_HOST:=127.0.0.1}" "${DB_PORT:=5432}" "${PG_ADMIN_USER:=postgres}"
PYTHON="${PYTHON:-python}"

echo "1. Kiểm tra mã băm"
(cd "$NGUON" && sha256sum -c SHA256SUMS)

TAM="$(mktemp -d)"; trap 'rm -rf "$TAM"' EXIT
for f in csdl.dump media.tar.gz; do
  if [[ -f "$NGUON/$f.gpg" ]]; then gpg --batch -o "$TAM/$f" -d "$NGUON/$f.gpg";
  elif [[ -f "$NGUON/$f" ]]; then cp "$NGUON/$f" "$TAM/$f"; fi
done
[[ -f "$TAM/csdl.dump" ]] || { echo "Không có csdl.dump"; exit 1; }

echo "2. Tạo CSDL mới $CSDL_DICH (chủ sở hữu $DB_USER)"
# -w: không hỏi mật khẩu (tránh treo khi chạy bằng cron); mật khẩu lấy từ ~/.pgpass hoặc PGPASSWORD.
TON_TAI="$(psql -w -h "$DB_HOST" -p "$DB_PORT" -U "$PG_ADMIN_USER" -d postgres -Atc \
  "SELECT 1 FROM pg_database WHERE datname='$CSDL_DICH'")" || {
  echo "Không kết nối được PostgreSQL bằng $PG_ADMIN_USER. Khai báo mật khẩu trong ~/.pgpass hoặc PGPASSWORD."; exit 1; }
if [[ "$TON_TAI" == "1" ]]; then
  echo "CSDL $CSDL_DICH đã tồn tại. Dừng để tránh ghi đè."; exit 1
fi
createdb -w -h "$DB_HOST" -p "$DB_PORT" -U "$PG_ADMIN_USER" -O "$DB_USER" "$CSDL_DICH"
# Phần mở rộng (extension) trong bản sao lưu: tài khoản quản trị tạo trước, rồi loại khỏi danh sách phục hồi,
# vì tài khoản ứng dụng không phải chủ của extension (lỗi "must be owner of extension" khi phục hồi).
pg_restore -l "$TAM/csdl.dump" > "$TAM/ds_day_du.txt"
{ grep -oP '^\d+; \d+ \d+ EXTENSION - \K\S+' "$TAM/ds_day_du.txt" || true; } | while read -r ext; do
  echo "   Tạo extension $ext"
  psql -w -h "$DB_HOST" -p "$DB_PORT" -U "$PG_ADMIN_USER" -d "$CSDL_DICH" -v ON_ERROR_STOP=1 -qc "CREATE EXTENSION IF NOT EXISTS \"$ext\""
done
grep -vE '^[0-9]+; [0-9]+ [0-9]+ (EXTENSION|COMMENT - EXTENSION) ' "$TAM/ds_day_du.txt" > "$TAM/ds_phuc_hoi.txt"

echo "3. Phục hồi dữ liệu"
PGPASSWORD="${DB_PASSWORD:-}" pg_restore -w -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$CSDL_DICH" --no-owner --exit-on-error -L "$TAM/ds_phuc_hoi.txt" "$TAM/csdl.dump"

if [[ -n "$MEDIA_DICH" && -f "$TAM/media.tar.gz" ]]; then
  echo "4. Giải nén media vào $MEDIA_DICH"
  mkdir -p "$MEDIA_DICH"; tar -C "$MEDIA_DICH" -xzf "$TAM/media.tar.gz"
fi

echo "5. Kiểm tra toàn vẹn nhật ký trên CSDL đã phục hồi"
(cd "$THU_MUC_DU_AN" && DB_NAME="$CSDL_DICH" "$PYTHON" manage.py kiem_tra_nhat_ky)
echo "Phục hồi xong vào CSDL $CSDL_DICH. Đổi DB_NAME trong .env khi đã kiểm tra đủ."
