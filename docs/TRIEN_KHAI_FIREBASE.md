# Đưa Kho HSTL lên Google Cloud (Firebase Hosting + Cloud Run + Cloud SQL)

> **Trạng thái kiểm thử:**
> - Đã chạy thử trên máy phát triển: chế độ Cloud Run của Waitress, đăng nhập qua cookie `__session`, CSRF với tên miền
>   Firebase, cách lấy IP từ X-Forwarded-For. Bộ kiểm thử 262 ca đều đạt.
> - Chưa chạy thật trên Google Cloud: ảnh Docker, `trien_khai.ps1`, lưu tệp lên Cloud Storage, job phục hồi.
>   Lần cài đầu phải kiểm tra từng bước.

## Kiến trúc

| Thành phần | Dịch vụ Google | Ghi chú |
|---|---|---|
| Địa chỉ truy cập, giao diện tĩnh | Firebase Hosting | `https://<project>.web.app`, HTTPS tự động, không cần cài chứng chỉ trên điện thoại |
| Ứng dụng Django | Cloud Run `kho-hstl` (Singapore) | 0–1 máy, 2 GB RAM. Không có người dùng thì máy tắt; lần mở đầu sau khi nghỉ chờ vài giây |
| CSDL | Cloud SQL PostgreSQL 17, `db-f1-micro` | Google tự sao lưu hằng ngày lúc 17:00 giờ VN và giữ 7 bản |
| Tệp đính kèm (bản quét) | Cloud Storage `<project>-kho-hstl-tep` | Kho riêng tư, chỉ đọc được qua ứng dụng (có kiểm tra quyền) |
| Khóa bí mật, mật khẩu CSDL | Secret Manager | Sinh ngẫu nhiên, không nằm trong mã nguồn |

Những thay đổi so với máy chủ ở chi nhánh:
- Tất cả cấu hình đều bật bằng biến môi trường, nên máy chủ Windows hiện tại vẫn chạy như cũ.
- **Cookie:** Firebase Hosting chỉ chuyển tiếp cookie tên `__session`. Vì vậy cấu hình đặt
  `SESSION_COOKIE_NAME=__session` và `CSRF_USE_SESSIONS=1`.
- **Lập phiếu không đăng nhập** (`/tra-cuu/lap-phieu/`): mặc định **tắt** trên Cloud (`MANG_NOI_BO` để trống). Muốn mở cho chi
  nhánh thì làm mục 5.
- **Giới hạn của Firebase Hosting:** mỗi yêu cầu chạy tối đa 60 giây, tệp tải lên vẫn giới hạn 20 MB.

## 1. Chuẩn bị (một lần)

1. Tạo project Firebase, chuyển sang gói **Blaze** (gắn tài khoản thanh toán). Ghi lại **Project ID**.
2. Đặt ngân sách cảnh báo trong Billing → Budgets & alerts, ví dụ 10 USD/tháng.
3. Trên máy Windows có mã nguồn (`C:\kho-hstl`), cài Google Cloud CLI:
   `winget install -e --id Google.CloudSDK`. Mở PowerShell mới rồi chạy `gcloud auth login`.
4. Đăng nhập Firebase CLI: chạy bước 2 một lần, kịch bản sẽ tự tải `firebase.exe` vào `deploy\google\`. Sau đó chạy
   `.\deploy\google\firebase.exe login` rồi chạy lại bước 2.

## 2. Cài đặt

Chạy trong PowerShell, tại `C:\kho-hstl`, sau khi `git pull`:

```powershell
.\deploy\google\trien_khai.ps1 -DuAn <project-id> -Buoc HaTang
.\deploy\google\trien_khai.ps1 -DuAn <project-id> -Buoc UngDung -KhongMigrate
```

- Bước `HaTang` tạo các thành phần sau: Cloud SQL (mất khoảng 10 phút), kho tệp, khóa bí mật, tài khoản dịch vụ.
- Bước `UngDung` làm các việc sau:
  - build ảnh bằng Cloud Build;
  - chạy dịch vụ trên Cloud Run;
  - tạo job `kho-hstl-lenh` (dùng để chạy lệnh `manage.py`);
  - đưa giao diện tĩnh lên Firebase Hosting.
- `-KhongMigrate`: để CSDL trống, chờ nạp dữ liệu cũ ở mục 3. Cài mới hoàn toàn thì bỏ tham số này.

## 3. Chuyển dữ liệu từ máy chủ ở chi nhánh

1. Báo người dùng ngừng nhập liệu.
2. Chạy sao lưu: `powershell -ExecutionPolicy Bypass -File scripts\sao_luu.ps1`.
3. Chạy lệnh chuyển dữ liệu:
   ```powershell
   .\deploy\google\trien_khai.ps1 -DuAn <project-id> -Buoc ChuyenDuLieu -BanSao C:\kho-hstl\sao_luu\<ngày-giờ>
   ```

Kịch bản làm lần lượt:
1. Tải bản sao lưu lên một kho tạm.
2. Chạy job `kho-hstl-phuc-hoi` (`scripts/phuc_hoi_cloud.sh`):
   - kiểm tra mã băm;
   - nạp CSDL, chỉ khi CSDL còn trống;
   - chép tệp đính kèm sang Cloud Storage;
   - `migrate`;
   - kiểm tra toàn vẹn nhật ký.
3. Xóa bản sao lưu khỏi kho tạm.

Sau đó:
- Đăng nhập `https://<project-id>.web.app` bằng tài khoản cũ.
- Mở vài hồ sơ có bản quét để xem tệp mở được.
- Vào Nhật ký → Kiểm tra toàn vẹn.
- Khi đã ổn: tắt hai tác vụ `KhoHSTL-UngDung` và `KhoHSTL-Caddy` trên máy cũ. Giữ máy cũ và bản sao lưu cuối ít nhất 1 tháng.

## 4. Cập nhật phiên bản mới

```powershell
git pull
.\deploy\google\trien_khai.ps1 -DuAn <project-id> -Buoc CapNhat
```

## 5. Mở lập phiếu không đăng nhập cho chi nhánh (tùy chọn)

Chỉ làm khi chi nhánh có **IP công cộng cố định**. Xem IP bằng cách mở `https://ifconfig.me` trên một máy ở chi nhánh.

1. Xác định số proxy đứng trước ứng dụng:
   - Chạy lại bước `CapNhat`, rồi thêm biến tạm `GHI_XFF=1` trong Cloud Run (Edit → Variables).
   - Mở trang từ chi nhánh.
   - Trong Logs, dòng `GHI_XFF ... xff=a, b, c` cho biết IP chi nhánh đứng thứ mấy tính từ bên phải. Số đó là
     `SO_PROXY_TIN_CAY`.
2. Bỏ `GHI_XFF`, rồi chạy:
   ```powershell
   .\deploy\google\trien_khai.ps1 -DuAn <project-id> -Buoc CapNhat -MangNoiBo <IP>/32 -SoProxyTinCay <số>
   ```
3. Kiểm tra: ở chi nhánh mở được `/tra-cuu/lap-phieu/`, dùng 4G thì bị yêu cầu đăng nhập.

## 6. Sao lưu, chi phí

- **CSDL:** Cloud SQL tự sao lưu hằng ngày. Khôi phục trong Console → SQL → Backups.
- **Tệp đính kèm:** Cloud Storage giữ tệp đã xóa 7 ngày (soft delete mặc định).
- **Bản lưu ở chi nhánh:** nên có thêm một bản ngoài Google, hằng tháng chạy
  `gcloud sql export sql kho-hstl-csdl gs://<project-id>-kho-hstl-chuyen/xuat.sql --database=kho_hstl`, rồi tải về.
- **Chi phí ước tính (giá 12/2026, chưa thuế):**
  - Cloud SQL `db-f1-micro` Singapore + 10 GB SSD: khoảng 12–15 USD/tháng;
  - Cloud Run khi ít người dùng: gần như miễn phí;
  - Cloud Storage, Firebase Hosting: dưới 1 USD.
  
  Theo dõi ở Billing.
