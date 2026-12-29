# Đưa Kho HSTL lên Render (ứng dụng) + Supabase (CSDL, tệp đính kèm), gói miễn phí

> **ĐÃ NGỪNG DÙNG từ 22/12/2026.** Ứng dụng chạy trong mạng nội bộ, xem `docs/CHUYEN_VE_MANG_NOI_BO.md`. Workflow giữ
> Render thức đã bỏ, `render.yaml` đặt `autoDeploy: false`. Muốn mở lại bản web: Render > kho-hstl > **Resume Web
> Service**, rồi **Manual Deploy** để lên mã mới nhất. Phần dưới giữ lại để tra cứu.

> **Trạng thái kiểm thử:**
> - Đã chạy thử trên máy phát triển: kết nối bằng `DATABASE_URL`, lưu và đọc tệp qua giao thức S3 (dùng máy giả lập
>   S3), WhiteNoise phục vụ tệp giao diện, Waitress ở chế độ Render. 262 ca kiểm thử đạt.
> - Chưa chạy thật trên Render và Supabase. Chưa chạy workflow sao lưu GitHub Actions.

## Giới hạn của gói miễn phí

- **Render:**
  - Máy 512 MB RAM.
  - Không có ai dùng 15 phút thì máy ngủ. Lần mở đầu sau đó chờ khoảng 1 phút.
  - Máy yếu, nên ứng dụng giữ kết nối CSDL giữa các yêu cầu (`DB_CONN_MAX_AGE`, mặc định 60 giây; đặt 0 để mở kết
    nối mới mỗi lần như trước) và tệp tĩnh có tên kèm mã băm, nén gzip, trình duyệt nhớ một năm.
  - 750 giờ chạy mỗi tháng, đủ cho một ứng dụng.
  - Ổ đĩa mất khi khởi động lại, nên tệp đính kèm phải để ở Supabase.
- **Supabase:**
  - CSDL 500 MB, kho tệp 1 GB.
  - Dự án tạm dừng nếu 7 ngày không hoạt động. Workflow sao lưu hằng ngày (mục 4) giữ cho dự án luôn hoạt động.
  - Không có sao lưu tự động.
- **Nhận giọng nói của trợ lý:** tắt, vì không có mô hình Vosk trên máy 512 MB. Nút micro tự ẩn, các phần khác của
  trợ lý vẫn chạy.
- **Trang không cần tài khoản (`/`, `/tra-cuu/lap-phieu/`, `/lap-ho-so/`):** mở cho mọi địa chỉ (`MANG_NOI_BO=0.0.0.0/0,::/0`), chi nhánh quyết định 07/12/2026. Ai có đường dẫn cũng gửi phiếu được; tra cứu hồ sơ phải đăng nhập (29/12/2026). Muốn thu hẹp lại chỉ mạng chi nhánh thì làm theo mục 6.

## 1. Supabase

1. Đăng nhập https://supabase.com (dùng tài khoản GitHub hoặc Google), bấm **New project**:
   - Name: `kho-hstl`.
   - Region: **Southeast Asia (Singapore)**.
   - Database password: bấm **Generate**, rồi **lưu lại mật khẩu này**.
2. **Tắt Data API (bắt buộc):** vào Project Settings → Data API → tắt **Enable Data API**.
   - Lý do: Supabase mặc định mở API web đọc và ghi các bảng trong schema `public`. Ứng dụng không dùng API này, nên
     phải tắt để không ai vào thẳng dữ liệu bằng khóa anon.
3. **Kho tệp:**
   - Vào Storage → **New bucket**, tên `kho-hstl-tep`, **không** tích Public.
   - Vào Storage → Settings (S3 Configuration), bấm **New access key**.
   - Ghi lại **Endpoint**, **Region**, **Access key ID** và **Secret access key**. Secret chỉ hiện một lần.
4. **Chuỗi kết nối:**
   - Bấm **Connect** (trên cùng) → **Session pooler**, chép chuỗi dạng
     `postgresql://postgres.<ref>:[YOUR-PASSWORD]@aws-...pooler.supabase.com:5432/postgres`.
   - Thay `[YOUR-PASSWORD]` bằng mật khẩu ở bước 1. Nếu mật khẩu có ký tự đặc biệt (`@ : / ?`) thì phải mã hóa URL.
   - Không dùng chuỗi Direct connection: chuỗi đó chỉ chạy qua IPv6, mà Render không có IPv6.

## 2. Chuyển dữ liệu từ máy chủ ở chi nhánh (làm TRƯỚC khi tạo dịch vụ Render)

Trên máy chủ Windows, trong PowerShell (thay CHUOI bằng chuỗi Session pooler ở mục 1.4):

```powershell
& "C:\Program Files\PostgreSQL\16\bin\pg_dump.exe" -h 127.0.0.1 -U postgres -d kho_hstl -Fc --no-owner --no-acl -f C:\kho-hstl\sao_luu\chuyen_supabase.dump
& "C:\Program Files\PostgreSQL\16\bin\pg_restore.exe" --no-owner --no-acl --exit-on-error -d "CHUOI" C:\kho-hstl\sao_luu\chuyen_supabase.dump
```

- Báo người dùng ngừng nhập liệu trước khi dump.
- CSDL Supabase phải còn trống. Nếu `pg_restore` báo lỗi giữa chừng, xóa project Supabase, tạo lại rồi làm lại.
- Có tệp đính kèm thì chép thư mục `C:\kho-hstl\media` lên bucket `kho-hstl-tep`, giữ nguyên cấu trúc thư mục. Tại
  thời điểm viết hướng dẫn, máy chủ chưa có tệp đính kèm nào.

## 3. Render

1. Đăng nhập https://render.com bằng tài khoản GitHub `cadihai-lab`, cho phép Render đọc kho `quan-ly-kho-hstl`.
2. Bấm **New → Blueprint**, chọn kho `quan-ly-kho-hstl`. Render đọc `render.yaml` và hỏi 4 giá trị:
   - `DATABASE_URL`: chuỗi Session pooler ở mục 1.4.
   - `S3_ENDPOINT_URL`: Endpoint ở mục 1.3, dạng `https://<ref>.storage.supabase.co/storage/v1/s3`.
   - `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`: lấy ở mục 1.3.
   - Nếu Region ở mục 1.3 khác `ap-southeast-1` thì sửa biến `S3_REGION` sau khi tạo.
3. Bấm **Apply**. Lần build đầu mất vài phút. Khi chạy, dịch vụ tự `migrate`; CSDL đã có dữ liệu thì bước này không
   đổi gì.
4. Mở `https://kho-hstl.onrender.com` (hoặc tên Render cấp), đăng nhập bằng tài khoản cũ, rồi vào Nhật ký → Kiểm tra
   toàn vẹn.

Gộp PR vào `main` không còn tự cập nhật Render (`autoDeploy: false`). Cần thì bấm **Manual Deploy** trên Render.

## 4. Sao lưu hằng ngày bằng GitHub Actions

1. Trên GitHub, vào kho → Settings → Secrets and variables → Actions → **New repository secret**. Tên
   `SUPABASE_DATABASE_URL`, giá trị là chuỗi Session pooler.
2. Vào tab Actions → **Sao lưu CSDL Supabase** → **Run workflow** để chạy thử.
   - Workflow chạy hằng ngày lúc 17:30 giờ Việt Nam.
   - Bản sao lưu (`csdl.dump`) tải về được trong trang của mỗi lần chạy và được giữ 30 ngày.
   - Phục hồi bằng `pg_restore` như mục 2.

Nên tải một bản về máy ở chi nhánh mỗi tháng.

## 5. Sau khi chuyển

- Tắt hai tác vụ `KhoHSTL-UngDung` và `KhoHSTL-Caddy` trên máy cũ khi đã dùng ổn bản mới.
- Giữ máy cũ và bản dump ít nhất 1 tháng.
- Ứng dụng đặt tại máy chủ nước ngoài (Render, Supabase ở Singapore). Bộ phận CNTT của chi nhánh đã được lưu ý.

## 6. IP máy khách, và thu hẹp trang không cần tài khoản về mạng chi nhánh

Giới hạn số phiếu mỗi máy và cột IP trong nhật ký cần `SO_PROXY_TIN_CAY` đúng; khi còn là 0, mọi người dùng chung IP của máy trung gian Render. Đo như sau (bước 3 chỉ làm khi muốn thu hẹp, và chi nhánh có IP công cộng cố định):

1. Trên Render, thêm biến `GHI_XFF=1`.
2. Mở trang từ chi nhánh. Xem dòng `GHI_XFF ... xff=...` trong Logs để biết IP chi nhánh đứng thứ mấy tính từ bên phải.
3. Đặt `SO_PROXY_TIN_CAY` bằng số đó (sửa trong `render.yaml`), nếu muốn thu hẹp thì `MANG_NOI_BO=<IP>/32`, rồi xóa `GHI_XFF`.
