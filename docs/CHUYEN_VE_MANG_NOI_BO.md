# Chuyển Kho HSTL từ Render + Supabase về máy chủ trong mạng nội bộ (không Internet)

Chi nhánh quyết định ngày 21/12/2026: không đưa hệ thống lên Internet nữa, chạy trong mạng nội bộ, mạng này
**không nối Internet**, phục vụ khoảng **500 người dùng**.

> Phạm vi đã kiểm thử (21/12/2026):
> - Thử tải trên máy Linux 4 nhân, 20.000 hồ sơ giả, người dùng giả đăng nhập rồi mở Tổng quan, Tra cứu, tìm kiếm,
>   chi tiết hồ sơ, Kho (kết quả ở mục 1).
> - Chạy nhiều tiến trình (`SO_TIEN_TRINH`), tiến trình con tự chạy lại và tự tắt theo tiến trình chính: thử trên Linux.
> - Caddyfile mới: `caddy validate` đạt.
> - Phục hồi bản xuất `pg_dump -n public` có lệnh `CREATE SCHEMA public`: thử trên PostgreSQL 16 (Linux).
> - Gói cài không cần mạng: GitHub Actions đóng gói và cài thử trên máy Windows của GitHub (chưa có CSDL).
> - **Chưa thử** trên máy chủ Windows thật của chi nhánh, chưa thử Task Scheduler với nhiều tiến trình, chưa thử truy
>   cập từ các chi nhánh loại II qua mạng nội bộ.

## 1. Máy chủ cho 500 người dùng

500 tài khoản không có nghĩa là 500 người bấm cùng một lúc. Thường mỗi lúc chỉ vài chục người đang thao tác.

Kết quả thử tải (máy thử 4 nhân, máy tạo tải chạy chung máy nên số đo còn thấp hơn máy chủ riêng):

| Cách chạy | Người dùng cùng lúc | Mỗi người bấm | 95% trang mở trong |
|---|---|---|---|
| 1 tiến trình (như máy chủ cũ) | 100 | khoảng 3 giây một lần | 1,3 giây |
| 4 tiến trình (`SO_TIEN_TRINH=4`) | 100 | khoảng 3 giây một lần | **0,13 giây** |
| 4 tiến trình | 300 | khoảng 1 giây một lần (quá tải cố ý) | 4,7 giây, không lỗi |

Đề nghị cấu hình máy chủ:
- Máy chủ hoặc máy bàn **chip x64 (Intel/AMD)**, không dùng laptop chip ARM như máy chủ tạm cũ.
- CPU 4 nhân trở lên (8 nhân càng tốt), RAM 16 GB, ổ SSD 256 GB trở lên.
- Một ổ thứ hai (hoặc ổ mạng/NAS trong mạng nội bộ) cho bản sao lưu thứ hai. Không còn bản sao lưu trên GitHub.
- Bộ lưu điện (UPS), cắm mạng dây, địa chỉ IP tĩnh do bộ phận CNTT cấp.
- Windows 10/11 Pro hoặc Windows Server 2019 trở lên, 64-bit.

Trong `.env`: `SO_TIEN_TRINH` bằng số nhân CPU (tối đa 8), `SO_LUONG_LUONG=8`. Caddyfile liệt kê đủ các cổng
`8000` đến `8000 + SO_TIEN_TRINH - 1`.

## 2. Chuẩn bị trên một máy có Internet

Máy chủ không có Internet, nên mọi thứ tải về một máy có Internet rồi chép qua USB (hoặc ổ mạng nội bộ).

1. **Bộ cài**, tải bằng trình duyệt:
   - Python **3.12**, bản Windows installer **64-bit** (python.org > Downloads > Windows).
   - PostgreSQL **17**, bản Windows x86-64 (enterprisedb.com > Download PostgreSQL). Dùng bản 17 cho khớp với
     Supabase: bản xuất dữ liệu làm bằng `pg_dump` 17, PostgreSQL 16 có thể không đọc được.
2. **Gói phần mềm**: trên GitHub, tab **Actions** > **Đóng gói cài đặt không cần mạng** > **Run workflow** (nhánh
   `main`). Chạy xong (khoảng 5 phút), mở lần chạy đó, tải tệp `goi-kho-hstl-ngoai-tuyen-...` ở mục Artifacts, giải
   nén. Trong đó có mã nguồn, thư viện Python, `caddy.exe` và kịch bản `cap_nhat_ngoai_tuyen.ps1`.
3. **Dữ liệu**: làm ở mục 4 vào ngày chuyển.

## 3. Cài máy chủ nội bộ

Làm theo `docs/HUONG_DAN_VAN_HANH.md` mục 1.3, với các thay đổi sau:

- Bước 1: cài Python 3.12 và PostgreSQL 17 từ bộ cài đã chép sang (không dùng `winget`).
- Bước 3 (đặt mã nguồn): thay `git clone` và `pip install` bằng:
  ```powershell
  powershell -ExecutionPolicy Bypass -File E:\goi-kho-hstl\cap_nhat_ngoai_tuyen.ps1 -DuAn C:\kho-hstl
  ```
  (`E:\goi-kho-hstl` là nơi giải nén gói.) Kịch bản chép mã nguồn, tạo `venv`, cài thư viện từ gói rồi dừng vì
  chưa có `.env`. Tạo `C:\kho-hstl\.env` từ `.env.example` như hướng dẫn, thêm:
  ```
  SO_TIEN_TRINH=4
  SO_LUONG_LUONG=8
  DJANGO_ALLOWED_HOSTS=<tên máy chủ>,<IP máy chủ>
  MEDIA_ROOT=C:\kho-hstl\media
  ```
  `MANG_NOI_BO` để mặc định (mọi dải địa chỉ riêng) hoặc ghi đúng các dải mạng của chi nhánh do CNTT cung cấp.
- Bước 4 (tạo CSDL): **chỉ tạo tài khoản** `kho_hstl_app`, **không** tạo CSDL `kho_hstl` và **không** chạy
  `migrate`, `tao_quan_tri`: CSDL sẽ được tạo từ dữ liệu chuyển về (mục 4), có sẵn mọi tài khoản người dùng.
- Bước 6 (Caddy): dùng `caddy.exe` trong gói. Chép `deploy\windows\Caddyfile`, sửa dòng đầu thành tên máy chủ và IP,
  ví dụ `khohstl, 10.1.2.3 {`. Giữ dòng `reverse_proxy` có đủ 4 cổng.
- Bước 7 (tác vụ): tác vụ `KhoHSTL-UngDung` vẫn chạy `scripts\chay_ung_dung.py`; với `SO_TIEN_TRINH=4` nó tự chạy
  4 tiến trình. Dừng tác vụ thì cả 4 tiến trình tắt theo.
- Bước 8 (tường lửa): mở cổng **443** cho các dải mạng nội bộ cần truy cập.
- Bước 10 (sao lưu): bắt buộc đặt `SAO_LUU_DICH_2` sang ổ khác hoặc NAS.

## 4. Chuyển dữ liệu (ngày chuyển)

1. Báo người dùng **ngừng nhập liệu** trên `kho-hstl.onrender.com` từ giờ đã định.
2. Trên GitHub: **Settings > Secrets and variables > Actions**, thêm 3 secret (lấy đúng giá trị đang khai báo trong
   Render > kho-hstl > Environment): `SUPABASE_S3_ENDPOINT` (= `S3_ENDPOINT_URL`), `SUPABASE_S3_KEY_ID`
   (= `S3_ACCESS_KEY_ID`), `SUPABASE_S3_SECRET` (= `S3_SECRET_ACCESS_KEY`). `SUPABASE_DATABASE_URL` đã có.
3. Tab **Actions** > **Xuất dữ liệu về mạng nội bộ** > **Run workflow**. Chạy xong, tải tệp
   `xuat-ve-noi-bo-...`, giải nén: có `csdl.dump`, `media.tar.gz`, `SHA256SUMS`, `dem_dong.txt`. Chép qua USB sang
   máy chủ, ví dụ `E:\xuat-ve-noi-bo`.
4. Trên máy chủ, PowerShell tại `C:\kho-hstl` (cần pgpass của `postgres` như mục 1.3 bước 2):
   ```powershell
   .\scripts\phuc_hoi.ps1 -Nguon E:\xuat-ve-noi-bo -CsdlDich kho_hstl -MediaDich C:\kho-hstl
   ```
   Kịch bản kiểm tra mã băm, tạo CSDL `kho_hstl`, nạp dữ liệu, giải nén tệp vào `C:\kho-hstl\media`, rồi kiểm tra
   chuỗi nhật ký. Phải thấy dòng báo nhật ký toàn vẹn.
5. Chạy tiếp:
   ```powershell
   .\venv\Scripts\python manage.py migrate
   .\venv\Scripts\python manage.py collectstatic --noinput
   ```
   rồi chạy tác vụ `KhoHSTL-UngDung` và Caddy. Đăng nhập thử bằng một tài khoản thật; so số hồ sơ trên Tổng quan
   với Render (hoặc với `dem_dong.txt`, dòng `ho_so_hoso`).
6. Trên Render: **kho-hstl > Settings > Suspend Web Service** để không ai nhập nhầm vào bản cũ. Làm lại được
   (Resume) nếu cần.

## 5. Máy trạm

- Địa chỉ truy cập: `https://<tên máy chủ>` hoặc `https://<IP máy chủ>`.
- Chứng chỉ: Caddy tự cấp (`tls internal`). Mỗi máy trạm phải tin chứng chỉ gốc `root.crt` của Caddy
  (`%AppData%\Caddy\pki\authorities\local\root.crt` trên máy chủ, dưới tài khoản chạy Caddy). Với 500 máy, đề nghị
  bộ phận CNTT đẩy chứng chỉ này xuống mọi máy bằng Group Policy, hoặc cấp chứng chỉ của hệ thống nội bộ cho máy chủ
  (thay `tls internal` bằng `tls <tệp .crt> <tệp .key>`).
- Chi nhánh loại II ở địa điểm khác chỉ truy cập được nếu mạng nội bộ nối tới máy chủ (CNTT kiểm tra định tuyến
  và tường lửa cổng 443).
- Người không có tài khoản vẫn tra cứu và lập phiếu tại `/tra-cuu/` từ địa chỉ trong `MANG_NOI_BO`.

## 6. Cập nhật phần mềm về sau

1. Trên máy có Internet: chạy lại **Đóng gói cài đặt không cần mạng**, tải gói, chép qua USB.
2. Trên máy chủ (PowerShell quyền thường, cùng tài khoản đặt tác vụ):
   ```powershell
   powershell -ExecutionPolicy Bypass -File E:\goi-kho-hstl\cap_nhat_ngoai_tuyen.ps1
   ```
   Kịch bản kiểm tra mã băm, **sao lưu trước**, dừng ứng dụng, chép mã nguồn mới (không đụng `.env`, `media`,
   `sao_luu`), cài thư viện từ gói, `migrate`, `collectstatic`, rồi chạy lại ứng dụng. Phiên bản đang chạy ghi trong
   `C:\kho-hstl\PHIEN_BAN.txt`.
3. Nếu `deploy\windows\Caddyfile` có thay đổi trong phiên bản mới thì sửa Caddyfile trên máy chủ theo, rồi
   `caddy reload --config <Caddyfile> --adapter caddyfile`.

## 7. Sau khi chuyển xong

- GitHub > Actions: **Disable workflow** cho "Giữ Render thức" và "Sao lưu CSDL Supabase" (không còn cần).
- Giữ Render (đã Suspend) và Supabase khoảng 1 tháng để phòng khi cần đối chiếu, sau đó xóa dịch vụ Render, xóa
  dự án Supabase, xóa các secret `SUPABASE_*` trên GitHub.
- Máy chủ không có Internet nên không cài được bản vá Windows tự động: CNTT cập nhật theo cách của chi nhánh
  (WSUS hoặc thủ công).
- Không thể điều khiển máy chủ từ xa qua Internet nữa: mọi lệnh trên máy chủ do cán bộ quản trị chạy tại chỗ.
