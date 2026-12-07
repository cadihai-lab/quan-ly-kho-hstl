#!/usr/bin/env bash
# Cài Kho HSTL lên một VPS Ubuntu 24.04 mới (Python 3.12, PostgreSQL 16, Caddy, Waitress, systemd).
#
# Cách dùng (chạy bằng root, từ thư mục mã nguồn đã tải về /srv/kho-hstl):
#   sudo bash deploy/linux/cai_dat_vps.sh <tên_miền> [<thư_mục_sao_lưu_từ_máy_cũ>]
#
# - Có thư mục sao lưu (do sao_luu.ps1 / sao_luu.sh tạo, có SHA256SUMS): kiểm tra mã băm, nạp CSDL và tệp đính kèm
#   của máy cũ, rồi kiểm tra toàn vẹn nhật ký. Không có: tạo CSDL trống và chạy migrate.
# - Chạy lại nhiều lần được: không ghi đè .env đã có, không nạp lại CSDL đã có dữ liệu.
# - Biến tùy chọn: IP_CHI_NHANH (IP công cộng của chi nhánh, cho phép tra cứu không đăng nhập từ chi nhánh;
#   để trống thì tắt tra cứu không đăng nhập), TAI_MO_HINH_GIONG=0 (không tải mô hình giọng nói).
set -euo pipefail

TEN_MIEN="${1:?Thiếu tên miền. Cách dùng: sudo bash deploy/linux/cai_dat_vps.sh <tên_miền> [<thư_mục_sao_lưu>]}"
BAN_SAO="${2:-}"
[[ $EUID -eq 0 ]] || { echo "Chạy bằng sudo (cần quyền root)."; exit 1; }
DA="$(cd "$(dirname "$0")/../.." && pwd)"
ND=khohstl
SAO_LUU_DIR=/srv/sao_luu
DB_NAME=kho_hstl
DB_USER=kho_hstl_app
buoc() { echo; echo "== $*"; }

buoc "1. Cài gói hệ thống"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q python3 python3-venv python3-dev build-essential postgresql postgresql-client caddy ufw unzip curl
timedatectl set-timezone Asia/Ho_Chi_Minh

buoc "2. Tường lửa: chỉ mở SSH, HTTP, HTTPS"
ufw allow OpenSSH >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw --force enable

buoc "3. Người dùng chạy ứng dụng ($ND) và thư mục"
id "$ND" >/dev/null 2>&1 || useradd --system --create-home --shell /bin/bash "$ND"
mkdir -p "$DA/media" "$SAO_LUU_DIR"
chown -R "$ND:$ND" "$DA" "$SAO_LUU_DIR"
chmod 750 "$SAO_LUU_DIR"
chay() { sudo -u "$ND" -H "$@"; }

buoc "4. Môi trường Python"
[[ -x "$DA/venv/bin/python" ]] || chay python3 -m venv "$DA/venv"
chay "$DA/venv/bin/pip" install -q --upgrade pip
chay "$DA/venv/bin/pip" install -q -r "$DA/requirements.txt"

buoc "5. Tệp cấu hình .env"
if [[ ! -f "$DA/.env" ]]; then
  KHOA="$("$DA/venv/bin/python" -c 'import secrets; print(secrets.token_urlsafe(50))')"
  MK="$("$DA/venv/bin/python" -c 'import secrets; print(secrets.token_hex(24))')"
  cat > "$DA/.env" <<EOT
DJANGO_SECRET_KEY=$KHOA
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=$TEN_MIEN
DB_NAME=$DB_NAME
DB_USER=$DB_USER
DB_PASSWORD=$MK
DB_HOST=127.0.0.1
DB_PORT=5432
MEDIA_ROOT=$DA/media
# Tra cứu và lập phiếu không đăng nhập: chỉ mở cho các địa chỉ này (IP công cộng của chi nhánh, dạng a.b.c.d/32).
# Để trống = tắt, ai cũng phải đăng nhập.
MANG_NOI_BO=${IP_CHI_NHANH:+$IP_CHI_NHANH/32}
SAO_LUU_DIR=$SAO_LUU_DIR
SAO_LUU_GIU_NGAY=30
EOT
  chown "$ND:$ND" "$DA/.env"; chmod 600 "$DA/.env"
  echo "Đã tạo .env (khóa bí mật và mật khẩu CSDL sinh ngẫu nhiên)."
else
  echo "Đã có .env, giữ nguyên."
fi
DB_PASSWORD="$(grep -E '^DB_PASSWORD=' "$DA/.env" | cut -d= -f2-)"

buoc "6. Tài khoản và CSDL PostgreSQL"
sudo -u postgres psql -v ON_ERROR_STOP=1 -q <<EOT
DO \$\$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '$DB_USER') THEN CREATE ROLE $DB_USER LOGIN; END IF;
END \$\$;
ALTER ROLE $DB_USER WITH LOGIN PASSWORD '$DB_PASSWORD';
EOT
CO_CSDL="$(sudo -u postgres psql -Atc "SELECT 1 FROM pg_database WHERE datname='$DB_NAME'")"
if [[ "$CO_CSDL" != "1" ]]; then
  sudo -u postgres createdb -O "$DB_USER" "$DB_NAME"
  if [[ -n "$BAN_SAO" ]]; then
    buoc "6b. Nạp dữ liệu từ máy cũ: $BAN_SAO"
    (cd "$BAN_SAO" && sha256sum -c SHA256SUMS)
    [[ -f "$BAN_SAO/csdl.dump" ]] || { echo "Không có csdl.dump trong $BAN_SAO"; exit 1; }
    # Ứng dụng không dùng extension; --no-owner: mọi bảng thuộc tài khoản ứng dụng.
    PGPASSWORD="$DB_PASSWORD" pg_restore -w -h 127.0.0.1 -U "$DB_USER" -d "$DB_NAME" --no-owner --no-acl \
      --exit-on-error "$BAN_SAO/csdl.dump"
    if [[ -f "$BAN_SAO/media.tar.gz" ]]; then
      # Bản sao lưu chứa thư mục "media/...": giải nén vào thư mục cha của MEDIA_ROOT
      tar -C "$DA" -xzf "$BAN_SAO/media.tar.gz"
      chown -R "$ND:$ND" "$DA/media"
    fi
  fi
else
  echo "CSDL $DB_NAME đã có, không nạp lại."
fi

buoc "7. Cập nhật cấu trúc CSDL, tệp giao diện, kiểm tra"
chay bash -c "cd '$DA' && venv/bin/python manage.py migrate --noinput && venv/bin/python manage.py collectstatic --noinput -v 0"
chay bash -c "cd '$DA' && venv/bin/python manage.py check --deploy --fail-level ERROR"
if [[ -n "$BAN_SAO" ]]; then
  chay bash -c "cd '$DA' && venv/bin/python manage.py kiem_tra_nhat_ky"
fi

buoc "8. Mô hình nhận giọng nói (tùy chọn)"
GIONG="$DA/giong/vosk-model-vn-0.4"
if [[ "${TAI_MO_HINH_GIONG:-1}" == "1" && ! -d "$GIONG" ]]; then
  if chay bash -c "mkdir -p '$DA/giong' && cd '$DA/giong' && curl -fsSLO https://alphacephei.com/vosk/models/vosk-model-vn-0.4.zip && unzip -q vosk-model-vn-0.4.zip && rm vosk-model-vn-0.4.zip"; then
    echo "Đã tải mô hình giọng nói."
  else
    echo "CẢNH BÁO: không tải được mô hình giọng nói; trợ lý vẫn chạy, chỉ ẩn nút micro."
  fi
fi

buoc "9. Dịch vụ systemd và Caddy"
thay() { sed -e "s#THU_MUC_DU_AN#$DA#g" -e "s#TEN_MIEN#$TEN_MIEN#g" "$1"; }
for f in kho-hstl.service kho-hstl-sao-luu.service kho-hstl-sao-luu.timer; do
  thay "$DA/deploy/linux/$f" > "/etc/systemd/system/$f"
done
chmod +x "$DA/scripts/sao_luu.sh"
systemctl daemon-reload
systemctl enable --now kho-hstl.service kho-hstl-sao-luu.timer
systemctl restart kho-hstl.service
[[ -f /etc/caddy/Caddyfile.goc ]] || cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.goc
thay "$DA/deploy/linux/Caddyfile" > /etc/caddy/Caddyfile
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
systemctl enable caddy
systemctl reload caddy || systemctl restart caddy

buoc "10. Kiểm tra"
sleep 3
systemctl --no-pager --lines=0 status kho-hstl.service || true
curl -s -o /dev/null -w "Ứng dụng (nội bộ): HTTP %{http_code}\n" -H "Host: $TEN_MIEN" -H "X-Forwarded-Proto: https" \
  http://127.0.0.1:8000/dang-nhap/ || true
echo
echo "Xong. Mở https://$TEN_MIEN (chứng chỉ cấp sau vài chục giây nếu tên miền đã trỏ về VPS)."
[[ -n "$BAN_SAO" ]] || echo "CSDL mới trống: tạo tài khoản quản trị bằng: sudo -u $ND bash -c 'cd $DA && venv/bin/python manage.py tao_quan_tri'"
echo "Sao lưu hằng ngày 17:30 vào $SAO_LUU_DIR (xem: systemctl list-timers kho-hstl-sao-luu.timer)."
