# Chuyển Kho HSTL từ máy chủ tại chi nhánh lên VPS

> **Chưa chạy thử trên VPS thật.** Các tệp trong `deploy/linux/` mới được kiểm tra cú pháp. Làm lần đầu thì đi từng
> bước, giữ máy chủ cũ chạy song song cho tới khi kiểm tra xong (bước 6).

Phù hợp: VPS Ubuntu 24.04, tối thiểu 2 CPU, 4 GB RAM, 40 GB SSD (mô hình giọng nói dùng khoảng 1 GB RAM).
Ubuntu 24.04 có sẵn PostgreSQL 16, cùng phiên bản với máy chủ Windows hiện tại. Nếu máy cũ dùng bản mới hơn 16 thì
không nạp được bản sao lưu: báo lại để đổi cách cài.

## 1. Chuẩn bị

1. Thuê VPS Ubuntu 24.04 ở nhà cung cấp trong nước; ghi lại **địa chỉ IP** và mật khẩu `root` (hoặc khóa SSH).
   Bật thêm tính năng sao lưu/snapshot của nhà cung cấp nếu có.
2. Mua **tên miền** (vd. `khohstl.vn`). Trong trang quản lý tên miền tạo bản ghi **A**: tên `@` (hoặc `kho`),
   giá trị là IP của VPS.
3. Lấy **IP công cộng của chi nhánh**: trên một máy ở chi nhánh, mở trang `https://ifconfig.me`. Hỏi nhà mạng xem
   IP này có cố định không. Không cố định thì để trống IP_CHI_NHANH ở bước 3: trang tra cứu không đăng nhập sẽ tắt,
   ai cũng phải đăng nhập.

## 2. Tải mã nguồn lên VPS

Kho mã nguồn là kho riêng tư, nên VPS cần một **khóa chỉ đọc** (deploy key). Đăng nhập VPS (Windows: PowerShell,
`ssh root@<IP_VPS>`), rồi chạy:

```bash
useradd --system --create-home --shell /bin/bash khohstl
sudo -u khohstl ssh-keygen -t ed25519 -N "" -f /home/khohstl/.ssh/id_ed25519
cat /home/khohstl/.ssh/id_ed25519.pub
```

Chép dòng vừa hiện vào GitHub: kho `quan-ly-kho-hstl` → Settings → Deploy keys → Add deploy key (không tích
"Allow write access"). Sau đó:

```bash
mkdir -p /srv/kho-hstl && chown khohstl:khohstl /srv/kho-hstl
sudo -u khohstl git clone git@github.com:cadihai-lab/quan-ly-kho-hstl.git /srv/kho-hstl
```

## 3. Lấy bản sao lưu từ máy cũ

1. Trên máy chủ cũ, báo người dùng tạm ngừng nhập liệu, rồi chạy sao lưu (PowerShell, trong `C:\kho-hstl`):
   `powershell -ExecutionPolicy Bypass -File scripts\sao_luu.ps1`
2. Chép thư mục sao lưu mới nhất (`C:\kho-hstl\sao_luu\<ngày-giờ>`) lên VPS:
   `scp -r C:\kho-hstl\sao_luu\<ngày-giờ> root@<IP_VPS>:/root/ban_sao`

## 4. Cài đặt

Trên VPS (thay tên miền và IP chi nhánh):

```bash
cd /srv/kho-hstl
IP_CHI_NHANH=<IP chi nhánh> bash deploy/linux/cai_dat_vps.sh <tên miền> /root/ban_sao
```

Kịch bản làm lần lượt:
- cài Python, PostgreSQL, Caddy;
- mở tường lửa (chỉ SSH, 80, 443);
- tạo `.env` với khóa bí mật và mật khẩu CSDL ngẫu nhiên;
- kiểm tra mã băm, nạp CSDL và tệp đính kèm, kiểm tra toàn vẹn nhật ký;
- tải mô hình giọng nói;
- cài dịch vụ tự chạy, sao lưu hằng ngày 17:30, HTTPS tự động.

Chạy lại kịch bản không làm mất dữ liệu: nó giữ `.env` và CSDL đã có.

## 5. Kiểm tra

- Mở `https://<tên miền>` trên máy tính và điện thoại (cả 4G, ngoài chi nhánh), đăng nhập bằng tài khoản cũ.
- Mở vài hồ sơ có tệp scan, xem tệp mở được.
- Ở chi nhánh: mở `/tra-cuu/` không đăng nhập phải được. Ngoài chi nhánh (4G): phải bị yêu cầu đăng nhập.
- Nhật ký → "Kiểm tra toàn vẹn".
- Thử sao lưu ngay: `systemctl start kho-hstl-sao-luu && tail /srv/sao_luu/sao_luu.log`.

## 6. Chuyển hẳn

Khi kiểm tra xong, báo người dùng địa chỉ mới, tắt hai tác vụ `KhoHSTL-UngDung` và `KhoHSTL-Caddy` trên máy cũ.
Giữ máy cũ và bản sao lưu cuối ít nhất 1 tháng. Mọi việc nhập liệu từ lúc sao lưu ở bước 3 tới lúc chuyển hẳn sẽ
không có trên VPS, nên không nhập liệu trong khoảng đó.

## 7. Vận hành trên VPS

| Việc | Lệnh (trên VPS) |
|---|---|
| Cập nhật phiên bản mới | `cd /srv/kho-hstl && sudo -u khohstl git pull && sudo -u khohstl venv/bin/pip install -q -r requirements.txt && sudo -u khohstl venv/bin/python manage.py migrate && sudo -u khohstl venv/bin/python manage.py collectstatic --noinput && systemctl restart kho-hstl` |
| Xem lỗi ứng dụng | `journalctl -u kho-hstl -n 100` |
| Xem lịch sao lưu | `systemctl list-timers kho-hstl-sao-luu.timer` |
| Phục hồi | `docs/HUONG_DAN_VAN_HANH.md` mục 5.2 (bản Linux `scripts/phuc_hoi.sh`) |

**Bản sao lưu thứ hai ngoài VPS:** bản sao lưu nằm trên chính VPS chưa đủ. Hằng tuần (hoặc đặt Task Scheduler trên một
máy ở chi nhánh) tải về: `scp -r root@<IP_VPS>:/srv/sao_luu D:\SaoLuu-VPS`. VPS giữ bản sao lưu 30 ngày
(`SAO_LUU_GIU_NGAY` trong `.env`).

**Bảo mật tối thiểu:** đổi mật khẩu `root` của VPS, hoặc chỉ dùng khóa SSH; không chia sẻ tệp `.env`.
