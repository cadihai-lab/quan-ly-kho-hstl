#!/usr/bin/env bash
# Sao lưu CSDL PostgreSQL và thư mục tệp (media) của hệ thống Kho HSTL.
#
# Mỗi lần chạy tạo một thư mục SAO_LUU_DIR/<thời điểm>/ gồm:
#   csdl.dump         bản sao lưu đầy đủ CSDL (pg_dump định dạng custom)
#   media.tar.gz      toàn bộ tệp đính kèm, bản số hóa
#   SHA256SUMS        mã băm để kiểm tra khi phục hồi
# Tùy chọn: mã hóa bằng GPG (SAO_LUU_GPG_NGUOI_NHAN) và chép sang nơi lưu thứ hai
# (SAO_LUU_DICH_2) để có 2 bản độc lập.
#
# Đọc cấu hình từ .env của dự án (DB_*, MEDIA_ROOT) và các biến:
#   SAO_LUU_DIR              thư mục lưu bản sao (mặc định ./sao_luu)
#   SAO_LUU_DICH_2           thư mục thứ hai (ổ khác/máy khác đã mount), để trống nếu chưa có
#   SAO_LUU_GIU_NGAY         số ngày giữ bản sao lưu cũ (mặc định 0 = không tự xóa)
#   SAO_LUU_GPG_NGUOI_NHAN   khóa GPG người nhận để mã hóa, để trống nếu không mã hóa
#
# Lưu ý: chính sách tần suất (hằng ngày, hằng tháng, kiểm tra hằng quý) đặt bằng cron
# theo quy định của chi nhánh; xem README.
set -euo pipefail

THU_MUC_DU_AN="$(cd "$(dirname "$0")/.." && pwd)"
if [[ -f "$THU_MUC_DU_AN/.env" ]]; then
  # Biến đã đặt sẵn (cron, ứng dụng gọi) được ưu tiên hơn .env, giống bản Windows
  DA_DAT="$(export -p)"
  set -a; # shellcheck disable=SC1091
  source <(grep -E '^[A-Z_][A-Z0-9_]*=' "$THU_MUC_DU_AN/.env"); set +a
  eval "$DA_DAT"
fi

: "${DB_NAME:=kho_hstl}" "${DB_USER:=kho_hstl_app}" "${DB_HOST:=127.0.0.1}" "${DB_PORT:=5432}"
: "${MEDIA_ROOT:=$THU_MUC_DU_AN/media}"
: "${SAO_LUU_DIR:=$THU_MUC_DU_AN/sao_luu}"
: "${SAO_LUU_DICH_2:=}" "${SAO_LUU_GIU_NGAY:=0}" "${SAO_LUU_GPG_NGUOI_NHAN:=}"
export PGPASSWORD="${DB_PASSWORD:-}"

THOI_DIEM="$(date +%Y%m%d-%H%M%S)"
# Hai lần chạy trong cùng một giây: thêm hậu tố để không ghi chồng (mkdir không -p là thao tác nguyên tử)
umask 077
mkdir -p "$SAO_LUU_DIR"
GOC="$THOI_DIEM"; n=1
until mkdir "$SAO_LUU_DIR/$THOI_DIEM" 2>/dev/null; do
  n=$((n + 1)); THOI_DIEM="$GOC-$n"
  [[ $n -le 50 ]] || { echo "Không tạo được thư mục sao lưu trong $SAO_LUU_DIR"; exit 1; }
done
DICH="$SAO_LUU_DIR/$THOI_DIEM"
NHAT_KY="$SAO_LUU_DIR/sao_luu.log"

ghi() { echo "$(date '+%F %T') $*" | tee -a "$NHAT_KY"; }
loi() { ghi "LỖI: $*"; rm -rf -- "$DICH"; exit 1; }
# Thất bại: ghi nhật ký và xóa thư mục dở dang (tránh để lại csdl.dump rỗng trông như bản sao lưu)
trap 'ghi "LỖI: sao lưu $THOI_DIEM thất bại ở dòng $LINENO"; rm -rf -- "$DICH"' ERR

ghi "Bắt đầu sao lưu $THOI_DIEM vào $DICH"
pg_dump -w -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -Fc -Z 6 -f "$DICH/csdl.dump"
pg_restore -l "$DICH/csdl.dump" > /dev/null || loi "tệp csdl.dump không đọc được"

if [[ -d "$MEDIA_ROOT" ]]; then
  tar -C "$(dirname "$MEDIA_ROOT")" -czf "$DICH/media.tar.gz" "$(basename "$MEDIA_ROOT")"
else
  ghi "Chưa có thư mục media ($MEDIA_ROOT), bỏ qua"
fi

if [[ -n "$SAO_LUU_GPG_NGUOI_NHAN" ]]; then
  for f in "$DICH"/csdl.dump "$DICH"/media.tar.gz; do
    [[ -f "$f" ]] || continue
    gpg --batch --yes --trust-model always -r "$SAO_LUU_GPG_NGUOI_NHAN" -o "$f.gpg" -e "$f"
    shred -u "$f" 2>/dev/null || rm -f "$f"
  done
fi

(cd "$DICH" && sha256sum -- * > SHA256SUMS)
ghi "Đã tạo: $(cd "$DICH" && ls -1 | tr '\n' ' ')"

if [[ -n "$SAO_LUU_DICH_2" ]]; then
  mkdir -p "$SAO_LUU_DICH_2"
  cp -a "$DICH" "$SAO_LUU_DICH_2/"
  (cd "$SAO_LUU_DICH_2/$THOI_DIEM" && sha256sum -c --quiet SHA256SUMS) || loi "bản sao thứ hai không khớp mã băm"
  ghi "Đã chép và kiểm tra bản thứ hai tại $SAO_LUU_DICH_2/$THOI_DIEM"
else
  ghi "CẢNH BÁO: chưa cấu hình SAO_LUU_DICH_2, mới có 1 bản sao lưu"
fi

if [[ "$SAO_LUU_GIU_NGAY" -gt 0 ]]; then
  find "$SAO_LUU_DIR" -mindepth 1 -maxdepth 1 -type d -name '20*' -mtime "+$SAO_LUU_GIU_NGAY" -print -exec rm -rf {} + \
    | while read -r d; do ghi "Đã xóa bản cũ $d"; done
fi
ghi "Hoàn tất sao lưu $THOI_DIEM"
