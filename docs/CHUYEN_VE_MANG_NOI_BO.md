# Chuyển Kho HSTL từ Render + Supabase về máy chủ trong mạng nội bộ (không Internet)

Chi nhánh quyết định ngày 21/12/2026: không đưa hệ thống lên Internet nữa, chạy trong mạng nội bộ, mạng này
**không nối Internet**, phục vụ khoảng **500 người dùng**.

> Phạm vi đã kiểm thử (21/12/2026):
> - Thử tải trên máy Linux 4 nhân, 20.000 hồ sơ giả, người dùng giả đăng nhập rồi mở Tổng quan, Tra cứu, tìm kiếm,
>   chi tiết hồ sơ, Kho (kết quả ở mục 1).
> - Chạy nhiều tiến trình (`SO_TIEN_TRINH`), tiến trình con tự chạy lại và tự tắt theo tiến trình chính: thử trên Linux.
> - Caddyfile mới: `caddy validate` đạt.
> - Phục hồi bản xuất `pg_dump -n public` có lệnh `CREATE SCHEMA public`: thử trên PostgreSQL 16 (Linux).
> - Bộ cài và bộ cập nhật: GitHub Actions cài thử trọn vẹn trên máy Windows sạch (Python, PostgreSQL 17, Caddy, tác vụ,
>   trang đăng nhập qua HTTPS), rồi cập nhật thử: dữ liệu còn nguyên, có bản sao lưu trước cập nhật.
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

## 2. Bộ cài và bộ cập nhật

Mỗi khi một thay đổi được gộp vào `main`, GitHub tự đóng gói, **cài thử trọn vẹn trên một máy Windows sạch**, cập
nhật thử và kiểm tra dữ liệu còn nguyên, rồi mới đăng lên trang **Releases** của repo
(https://github.com/cadihai-lab/quan-ly-kho-hstl/releases, phải đăng nhập GitHub). Mỗi bản có 2 tệp:

| Tệp | Dùng khi | Có gì |
|---|---|---|
| `KhoHSTL_CaiDat_<số>.zip` | Cài lần đầu trên máy chủ | Mã nguồn, thư viện, Caddy, bộ cài Python 3.12 và PostgreSQL 17 |
| `KhoHSTL_CapNhat_<số>.zip` | Máy chủ đã cài, cần cập nhật | Mã nguồn, thư viện, Caddy (không có bộ cài) |

Cách dùng cả hai giống nhau: tải về máy có Internet, chép qua USB sang máy chủ, **giải nén**, bấm đúp
**`CAI_DAT.bat`** (Windows hỏi quyền Administrator: chọn Yes). Kịch bản tự biết là cài mới hay cập nhật.

## 3. Cài lần đầu (bộ cài)

Bấm đúp `CAI_DAT.bat` trong thư mục đã giải nén. Kịch bản tự làm:

1. Cài Python 3.12 và PostgreSQL 17 nếu máy chưa có (mật khẩu `postgres` tạo ngẫu nhiên). Máy đã có PostgreSQL
   thì hỏi mật khẩu `postgres`.
2. Chép mã nguồn vào `C:\kho-hstl`, cài thư viện (không cần mạng).
3. Tạo `C:\kho-hstl\.env` (khóa bí mật, mật khẩu CSDL ngẫu nhiên; tên máy và các IP của máy; `SO_TIEN_TRINH` bằng
   số nhân CPU, tối đa 8). Chỉ Administrator đọc được tệp này.
4. Dữ liệu:
   - Có bản xuất dữ liệu (mục 4) đặt trong thư mục `du_lieu` cạnh `CAI_DAT.bat` (hoặc chạy
     `CAI_DAT.ps1 -DuLieu <thư mục>`): nạp toàn bộ dữ liệu và tệp đính kèm, kiểm tra chuỗi nhật ký. Mọi tài khoản
     người dùng giữ nguyên.
   - Không có: tạo CSDL trống và tài khoản `quantri` với mật khẩu tạm (phải đổi ở lần đăng nhập đầu).
5. Cấu hình Caddy tại `C:\caddy` (HTTPS, chia tải cho các tiến trình), tạo 3 tác vụ chạy bằng tài khoản SYSTEM:
   `KhoHSTL-UngDung`, `KhoHSTL-Caddy` (tự chạy khi bật máy) và `KhoHSTL-SaoLuu` (17:30 hằng ngày).
6. Mở cổng 443 trên tường lửa Windows, tắt chế độ ngủ khi cắm điện.
7. Thử mở `https://localhost`, rồi ghi kết quả vào `C:\kho-hstl\KET_QUA_CAI_DAT.txt`: địa chỉ truy cập, tài khoản
   quản trị (nếu có), nơi để chứng chỉ gốc cho máy trạm `C:\kho-hstl\CHUNG_CHI_GOC_cai_vao_may_tram.crt`.

Sau khi cài: sửa `SAO_LUU_DICH_2` trong `.env` sang ổ khác hoặc ổ mạng (bản sao lưu thứ hai).
Máy chủ nên đặt IP tĩnh trước khi cài: tên và IP lúc cài được ghi vào `.env` và Caddyfile.

## 4. Chuyển dữ liệu từ Render/Supabase (ngày chuyển)

1. Báo người dùng **ngừng nhập liệu** trên `kho-hstl.onrender.com` từ giờ đã định.
2. Trên GitHub: **Settings > Secrets and variables > Actions**, thêm 3 secret (lấy đúng giá trị đang khai báo trong
   Render > kho-hstl > Environment): `SUPABASE_S3_ENDPOINT` (= `S3_ENDPOINT_URL`), `SUPABASE_S3_KEY_ID`
   (= `S3_ACCESS_KEY_ID`), `SUPABASE_S3_SECRET` (= `S3_SECRET_ACCESS_KEY`). `SUPABASE_DATABASE_URL` đã có.
3. Tab **Actions** > **Xuất dữ liệu về mạng nội bộ** > **Run workflow**. Chạy xong, tải tệp
   `KhoHSTL_NapDuLieuWeb_...`, giải nén: trong thư mục `du_lieu` có `csdl.dump`, `media.tar.gz`, `SHA256SUMS`, `dem_dong.txt`.
4. Chép thư mục `du_lieu` đó vào bên trong thư mục bộ cài đã giải nén, rồi cài như mục 3.
   Máy chủ đã cài sẵn với CSDL trống mà muốn nạp lại dữ liệu: hỏi trước, vì phải đổi tên CSDL cũ.
5. Đăng nhập thử bằng một tài khoản thật; so số hồ sơ trên Tổng quan với Render (hoặc với `dem_dong.txt`, dòng
   `ho_so_hoso`).
6. Trên Render: **kho-hstl > Settings > Suspend Web Service** để không ai nhập nhầm vào bản cũ. Làm lại được
   (Resume) nếu cần.

## 4b. Máy đã cài bản cũ (ví dụ laptop LONGNGUYEN): cập nhật và nạp dữ liệu mới nhất

Máy đã có `C:\kho-hstl\.env` thì bộ cài chạy ở chế độ CẬP NHẬT và giữ nguyên CSDL đang có. Để lấy dữ liệu mới
nhất từ Render về máy đó:

1. Báo ngừng nhập liệu trên Render, chạy **Xuất dữ liệu về mạng nội bộ** (mục 4 bước 3), tải
   `KhoHSTL_NapDuLieuWeb_<số>.zip` ở cuối trang lần chạy, giải nén. Gói gồm bộ cập nhật mới nhất và sẵn thư mục `du_lieu`.
2. Nếu có `du_lieu\TEP_DINH_KEM_CHUA_CHUYEN.txt`: các tệp đính kèm trong đó chưa có trong gói (thiếu secret S3,
   mục 4 bước 2). Dữ liệu vẫn nạp được, tệp chuyển bổ sung sau.
3. Bấm đúp `CAI_DAT.bat`. Khi kịch bản hỏi, gõ `NAP` rồi Enter. Nếu hỏi mật khẩu `postgres` thì nhập (khi gõ không
   hiện chữ). Nạp lỗi thì ứng dụng vẫn chạy với CSDL cũ.
4. Kịch bản sao lưu CSDL đang dùng, cập nhật phần mềm, nạp dữ liệu vào **CSDL mới** tên `kho_hstl_<ngày giờ>`,
   kiểm tra chuỗi nhật ký, rồi đổi `DB_NAME` trong `.env` sang CSDL mới (bản `.env` cũ lưu thành
   `.env.truoc_nap_<ngày giờ>`). **CSDL cũ không bị xóa**: muốn quay lại thì sửa `DB_NAME` về tên cũ và chạy lại tác vụ
   `KhoHSTL-UngDung`.
5. Máy có PostgreSQL 16 (như laptop) không đọc được `csdl.dump` của bản 17: kịch bản tự dùng `csdl.sql`.

Laptop chip ARM chạy được (Python x64 chạy giả lập) nhưng chậm hơn máy x64: phù hợp chạy thử, chưa đủ cho 500 người.

## 5. Máy trạm

- Địa chỉ truy cập: `https://<tên máy chủ>` hoặc `https://<IP máy chủ>`.
- Chứng chỉ: Caddy tự cấp (`tls internal`). Mỗi máy trạm phải tin chứng chỉ gốc `root.crt` của Caddy
  (`%AppData%\Caddy\pki\authorities\local\root.crt` trên máy chủ, dưới tài khoản chạy Caddy). Với 500 máy, đề nghị
  bộ phận CNTT đẩy chứng chỉ này xuống mọi máy bằng Group Policy, hoặc cấp chứng chỉ của hệ thống nội bộ cho máy chủ
  (thay `tls internal` bằng `tls <tệp .crt> <tệp .key>`).
- Chi nhánh loại II ở địa điểm khác chỉ truy cập được nếu mạng nội bộ nối tới máy chủ (CNTT kiểm tra định tuyến
  và tường lửa cổng 443).
- Người không có tài khoản lập phiếu tại `/tra-cuu/lap-phieu/` từ địa chỉ trong `MANG_NOI_BO`; tra cứu hồ sơ phải đăng nhập.

## 6. Cập nhật phần mềm về sau

1. Khi cần điều chỉnh: yêu cầu trong dự án Claude; thay đổi được gộp vào `main` thì GitHub tự tạo bản mới ở
   Releases (khoảng 15 phút).
2. Tải `KhoHSTL_CapNhat_<số>.zip`, chép qua USB, giải nén, bấm đúp `CAI_DAT.bat`.
3. Kịch bản kiểm tra mã băm, **sao lưu CSDL và tệp trước**, dừng ứng dụng, chép mã nguồn mới, cài thư viện,
   `migrate`, `collectstatic`, chạy lại ứng dụng. Không đụng tới CSDL đang có, `.env`, `media`, `sao_luu`, Caddyfile.
   Phiên bản đang chạy ghi trong `C:\kho-hstl\PHIEN_BAN.txt`.
4. Cập nhật lỗi giữa chừng: dữ liệu vẫn còn, và có bản sao lưu vừa tạo trong `C:\kho-hstl\sao_luu`. Chạy lại bộ
   cập nhật, hoặc chạy lại bản cập nhật trước đó.

## 7. Sau khi chuyển xong

- Workflow giữ Render thức đã bỏ và Render không còn tự triển khai (22/12/2026).
- Giữ workflow "Sao lưu CSDL Supabase" cho đến khi dữ liệu web đã nạp và đối chiếu xong trên máy chủ nội bộ: nó sao lưu
  dữ liệu web hằng ngày và giữ cho Supabase miễn phí không tạm dừng. Sau đó mới **Disable workflow** ở tab Actions.
- Giữ Render (đã Suspend) và Supabase khoảng 1 tháng để phòng khi cần đối chiếu, sau đó xóa dịch vụ Render, xóa
  dự án Supabase, xóa các secret `SUPABASE_*` trên GitHub.
- Máy chủ không có Internet nên không cài được bản vá Windows tự động: CNTT cập nhật theo cách của chi nhánh
  (WSUS hoặc thủ công).
- Không thể điều khiển máy chủ từ xa qua Internet nữa: mọi lệnh trên máy chủ do cán bộ quản trị chạy tại chỗ.
