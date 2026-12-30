# Hướng dẫn cài đặt, vận hành, sao lưu và phục hồi

Hệ thống quản lý kho lưu trữ hồ sơ, tài liệu (Kho HSTL) — Agribank Chi nhánh Khánh Hòa.
Tài liệu này dành cho người cài đặt (quản trị hệ thống) và người dùng nghiệp vụ. Chi tiết kỹ thuật xem `README.md`.

> Phạm vi đã kiểm thử: máy Linux (Ubuntu), Python 3.13, PostgreSQL 16, trình duyệt Chromium khổ máy tính và
> điện thoại (390 px); chạy ứng dụng bằng Waitress sau proxy (giả lập trên Linux). Windows:
> đã chạy thử trên máy Windows 11 (chip ARM) của chi nhánh ngày 02/12/2026: cài đặt, Waitress, sao lưu (kể cả nhiều
> lần chạy cùng lúc, tắt ngang giữa chừng), phục hồi, kiểm tra cấu hình Caddy đạt. Chưa chạy Caddy thật, chưa thử Task Scheduler và truy cập từ điện thoại.
> Chưa thử với máy in nhãn thật và chưa quét QR bằng điện thoại thật.

## 1. Cài đặt máy chủ

### 1.1. Yêu cầu

- Máy chủ tạm của chi nhánh là Windows 11: làm theo mục 1.3. Máy Linux: làm theo mục 1.2.
- **Máy chủ trong mạng nội bộ không có Internet, khoảng 500 người dùng** (quyết định 21/12/2026): làm theo
  `docs/CHUYEN_VE_MANG_NOI_BO.md` (cài từ gói không cần mạng, chuyển dữ liệu từ Supabase, chạy nhiều tiến trình).
- Đưa lên Google Cloud (Firebase Hosting + Cloud Run + Cloud SQL): làm theo `docs/TRIEN_KHAI_FIREBASE.md`.
- Đưa lên Render + Supabase (gói miễn phí): làm theo `docs/TRIEN_KHAI_RENDER.md`.
- Python 3.12 trở lên, PostgreSQL 16 trở lên, ổ đĩa thứ hai (hoặc máy khác) để chứa bản sao lưu thứ hai.
- Đọc mục "Triển khai thật (lưu ý)" trong README trước khi đưa dữ liệu thật vào, nhất là các rủi ro khi đặt máy
  chủ trên máy tính cá nhân và khi mở truy cập từ điện thoại ngoài mạng nội bộ.

### 1.2. Các bước (Linux)

1. Tải mã nguồn, tạo môi trường Python, cài gói: theo mục "Cài đặt (máy phát triển)" trong README.
2. Tạo tệp `.env` từ `.env.example`:
   - `DJANGO_DEBUG=0`;
   - `DJANGO_SECRET_KEY` là chuỗi ngẫu nhiên dài, không dùng lại của máy thử;
   - `DB_PASSWORD` là mật khẩu mạnh;
   - `DJANGO_ALLOWED_HOSTS` là tên hoặc địa chỉ máy chủ.
3. Tạo CSDL và tài khoản PostgreSQL. Chạy `python manage.py migrate`, rồi `python manage.py collectstatic`.
4. Tạo tài khoản quản trị đầu tiên bằng lệnh `python manage.py tao_quan_tri` (xem README).
5. Chạy ứng dụng sau HTTPS (Nginx + Gunicorn). Không chạy `runserver` khi dùng thật.
6. Đặt lịch sao lưu (mục 4) và **chạy thử phục hồi một lần** (mục 5) trước khi nhập dữ liệu thật.

Không chạy `tao_du_lieu_thu` trên máy dùng thật: lệnh này chỉ tạo dữ liệu giả để thử.

### 1.3. Cài trên Windows 11 (máy chủ tạm)

Mô hình chạy:
- PostgreSQL chạy như dịch vụ Windows.
- Ứng dụng chạy bằng Waitress, chỉ nghe ở `127.0.0.1:8000`.
- Caddy làm cổng HTTPS duy nhất cho máy trạm và điện thoại.
- Sao lưu bằng PowerShell, đặt lịch bằng Task Scheduler.

Gunicorn không chạy trên Windows, vì vậy dùng Waitress thay thế. Ứng dụng bắt buộc dùng HTTPS khi
`DJANGO_DEBUG=0`: nếu truy cập bằng http thì không đăng nhập được.

1. **Cài phần mềm** (bản 64-bit). Có thể dùng `winget` cho Python, Git, Caddy:
   `winget install -e --id Python.Python.3.12`, `Git.Git`, `CaddyServer.Caddy`.
   - **Máy chip ARM** (Settings → System → About → "System type" ghi "ARM-based processor"): phải dùng Python bản
     **x64** (`winget install -e --id Python.Python.3.12 --architecture x64`). Thư viện kết nối PostgreSQL
     (psycopg) chưa có bản cho Python ARM nên cài thư viện sẽ lỗi; bản x64 chạy bằng giả lập của Windows.
   - PostgreSQL 16: tải bộ cài Windows x86-64 của EDB **bằng trình duyệt** (trang tải chặn winget, lỗi 403).
     Giữ cổng 5432. Đặt mật khẩu **mạnh** cho tài khoản `postgres` (không dùng kiểu 123456), không dấu tiếng Việt.
2. **Lưu mật khẩu `postgres` vào pgpass** để các kịch bản sao lưu, phục hồi chạy không cần hỏi mật khẩu.
   Mở Notepad bằng lệnh PowerShell `notepad "$env:APPDATA\postgresql\pgpass.conf"` (tạo thư mục `postgresql` trước
   nếu chưa có: `mkdir "$env:APPDATA\postgresql"`), gõ 2 dòng, thay MAT_KHAU bằng mật khẩu (có `:` hoặc `\` thì
   thêm `\` phía trước), lưu lại:
   ```
   127.0.0.1:5432:*:postgres:MAT_KHAU
   localhost:5432:*:postgres:MAT_KHAU
   ```
   Kiểm tra: `& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -w -h 127.0.0.1 -U postgres -d postgres -c "select 1"`
   phải in ra 1. Tệp này nằm trong hồ sơ người dùng Windows: tác vụ sao lưu phải chạy bằng chính tài khoản đó.
3. **Đặt mã nguồn** tại `C:\kho-hstl` (`git clone`). Mở PowerShell tại thư mục đó. Dùng đường dẫn đầy đủ tới
   `python.exe` vì lệnh `py` có thể chưa có (đường dẫn thường là
   `$env:LOCALAPPDATA\Programs\Python\Python312\python.exe`):
   ```powershell
   & "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv venv
   .\venv\Scripts\pip install -r requirements.txt
   copy .env.example .env    # rồi sửa .env như mục 1.2 bước 2
   ```
   Trong `.env` đặt `MEDIA_ROOT=C:\kho-hstl\media` và `DJANGO_ALLOWED_HOSTS` là tên máy mà người dùng gõ vào trình duyệt.
4. **Tạo CSDL**: mở "SQL Shell (psql)" bằng tài khoản `postgres`, rồi chạy (ứng dụng không cần extension nào):
   ```sql
   CREATE ROLE kho_hstl_app LOGIN PASSWORD 'mat-khau-manh';
   CREATE DATABASE kho_hstl OWNER kho_hstl_app;
   ```
   Ghi mật khẩu này vào `DB_PASSWORD` trong `.env`.
   Sau đó chạy trong PowerShell:
   ```powershell
   .\venv\Scripts\python manage.py migrate
   .\venv\Scripts\python manage.py collectstatic --noinput
   .\venv\Scripts\python manage.py tao_quan_tri --ten-dang-nhap quantri --ho-ten "Quản trị hệ thống" --ma-don-vi CN-KH --ten-don-vi "Agribank Chi nhánh Khánh Hòa"
   ```
5. **Chạy ứng dụng**: `.\venv\Scripts\python scripts\chay_ung_dung.py`.
6. **HTTPS bằng Caddy**:
   - Chép `deploy\windows\Caddyfile` ra cạnh `caddy.exe`. Sửa tên máy và đường dẫn `staticfiles`.
   - Chạy `caddy run --config Caddyfile`.
   - Với `tls internal`, Caddy tự cấp chứng chỉ nội bộ. Mỗi máy trạm và điện thoại phải cài chứng chỉ gốc của Caddy
     một lần (Caddy lưu tệp `root.crt` trong `%AppData%\Caddy\pki\authorities\local`), nếu không trình duyệt sẽ
     cảnh báo. Nếu CNTT chi nhánh cấp chứng chỉ thì dùng chứng chỉ đó.
7. **Tự chạy khi bật máy**: tạo 2 tác vụ trong Task Scheduler.
   - Mỗi tác vụ chọn "At startup", "Run whether user is logged on or not". Không chọn "Run with highest privileges":
     ứng dụng và Caddy không cần quyền Administrator, và để quyền thường thì cán bộ (hoặc công cụ hỗ trợ) khởi động
     lại tác vụ được mà không cần mở PowerShell bằng quyền Administrator.
   - Tác vụ ứng dụng: chạy `C:\kho-hstl\venv\Scripts\python.exe` với tham số `scripts\chay_ung_dung.py`,
     "Start in" là `C:\kho-hstl`.
   - Tác vụ Caddy: chạy `caddy.exe` với tham số `run --config Caddyfile`.
   - Bỏ chọn "Stop the task if it runs longer than…" ở cả hai tác vụ.
8. **Tường lửa Windows**: chỉ mở cổng 443 (Caddy). Không mở 8000 (Waitress) và 5432 (PostgreSQL) ra ngoài.
9. **Không cho máy ngủ**: trong Power settings, đặt "Sleep: Never" khi cắm điện. Nếu máy ngủ thì hệ thống ngừng.
10. **Sao lưu**: tạo tác vụ hằng ngày, chạy
   `powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\kho-hstl\scripts\sao_luu.ps1`.
   - Đặt biến `SAO_LUU_DIR`, `SAO_LUU_DICH_2` trong `.env`. Nơi thứ hai phải là ổ khác hoặc ổ mạng.
   - Kịch bản tự tìm `pg_dump` trong `C:\Program Files\PostgreSQL\<phiên bản>\bin`; chỉ đặt `PG_BIN` nếu cài chỗ khác.
   - Bật BitLocker cho các ổ chứa bản sao lưu.
11. **Chạy thử phục hồi** một lần trước khi nhập dữ liệu thật (mục 5.2, bản PowerShell).

Nhật ký hệ thống ghi đúng địa chỉ IP của người dùng: Waitress chỉ tin tiêu đề `X-Forwarded-For` do Caddy
gửi từ chính máy chủ.

Trang lập phiếu không cần đăng nhập (`/tra-cuu/lap-phieu/`) chỉ mở cho địa chỉ trong `MANG_NOI_BO` (tệp `.env`,
mặc định mọi dải địa chỉ riêng). Nếu mở cổng cho điện thoại từ ngoài vào qua bộ định tuyến, kiểm tra trong nhật ký
rằng truy cập từ ngoài hiện địa chỉ công cộng (không phải địa chỉ của bộ định tuyến); nếu không, thu hẹp
`MANG_NOI_BO` về đúng dải mạng nội bộ, ví dụ `MANG_NOI_BO=192.168.1.0/24`, rồi khởi động lại ứng dụng.

## 2. Khai báo ban đầu (quản trị và lưu trữ)

Làm theo thứ tự sau, vì mỗi bước dùng dữ liệu của bước trước:

| Bước | Ai làm | Trang | Ghi chú |
|---|---|---|---|
| 1. Đơn vị (phòng, bộ phận) | Quản trị | Đơn vị | Mã đơn vị dùng để gợi ý khi nhập sổ cũ |
| 2. Tài khoản, phân công vai trò | Quản trị | Người dùng, Vai trò | Giao quyền tối thiểu cần thiết; quyền mặc định sửa được ở trang Vai trò |
| 3. Danh mục hồ sơ và thời hạn | Cán bộ lưu trữ | Danh mục hồ sơ | Nhập tệp danh mục QĐ 1876, **đối chiếu với bản giấy** rồi mới ghi nhận ban hành |
| 4. Phông lưu trữ | Cán bộ lưu trữ | Hồ sơ → Phông | |
| 5. Kho, phòng, giá, ngăn; sức chứa | Quản lý kho | Kho | Sức chứa tính theo số hộp |
| 6. Hộp/cặp, in nhãn M08 có QR | Quản lý kho | Hộp | Dán nhãn để quét khi kiểm kê |
| 7. Nhập sổ quản lý hồ sơ cũ (Excel) | Cán bộ lưu trữ | Hồ sơ → Nhập dữ liệu cũ | Dòng không rõ được đánh dấu "cần rà soát", hệ thống không tự đoán |
| 8. Sơ đồ mặt bằng kho (không bắt buộc) | Quản trị máy chủ | Lệnh `nap_so_do` | Xem dưới bảng |

**Tự vẽ sơ đồ kho.** Người có quyền quản lý vị trí kho mở *Kho và sơ đồ*, bấm **Vẽ sơ đồ** (hoặc **Sửa sơ đồ**): kéo thả
dãy, kệ, tường, cửa, cầu thang, chữ rồi bấm **Lưu sơ đồ**. Dãy, kệ vẽ mới được tạo luôn trong danh sách vị trí; vị trí đã
tạo không xóa được, chỉ ngừng sử dụng. Kệ đánh số từ trái sang phải, từ ngoài (gần
cửa) vào trong; tầng kệ đánh số từ trên xuống dưới; đặt kệ xong nhập ngay số tầng của từng kệ. Bỏ kệ khỏi bản vẽ không ảnh hưởng hồ sơ. Bớt số tầng kệ chỉ được khi tầng đó đã
trống. Bản vẽ dở được giữ tạm trên trình duyệt của máy đang dùng.

**Nạp sơ đồ từ tệp.** Cách khác dành cho người quản trị: sơ đồ là tệp JSON (cấu trúc ghi ở đầu phần sơ đồ trong `apps/kho/dich_vu.py`): khung vẽ,
nét tường và cửa, chữ, và các ô kệ gắn với mã vị trí đã có của kho. Ứng dụng kiểm tra tệp trước khi lưu (mã kệ
phải thuộc đúng kho, nét vẽ chỉ gồm lệnh đường thẳng, cung). Nạp bằng:

```
.\venv\Scripts\python.exe manage.py nap_so_do VH D:\duong-dan\so_do_VH.json --nguoi <tên đăng nhập> --kiem-tra
.\venv\Scripts\python.exe manage.py nap_so_do VH D:\duong-dan\so_do_VH.json --nguoi <tên đăng nhập>
```

Lần đầu chạy với `--kiem-tra` (chỉ kiểm tra, không lưu). Sau khi nạp, trang Kho và mọi trang vị trí con hiện sơ
đồ: bấm vào kệ để mở, mỗi kệ ghi số hộp đang đặt, kệ chứa vị trí đang xem tô đỏ. Sắp xếp lại kho thì sửa tệp và
nạp lại; việc nạp được ghi nhật ký.

### Có văn bản sửa đổi, bổ sung danh mục

1. Quản trị hệ thống hoặc cán bộ lưu trữ mở **Danh mục hồ sơ**, vào danh mục đang hiệu lực, bấm **Lập bản sửa đổi, bổ sung**, nhập
   số, ngày, người ký, ngày hiệu lực của văn bản mới và đính kèm bản quét. Phần mềm chép sẵn mọi dòng của danh mục cũ.
2. Bấm **Thêm dòng**, **Sửa** hoặc **Bỏ** ở những dòng văn bản mới thay đổi. Bảng **Thay đổi so với QĐ ...** liệt kê đủ để soát.
3. Đối chiếu với bản giấy rồi bấm **Ghi nhận ban hành**. Bản mới thay bản cũ. Quản trị hệ thống được tự ghi nhận bản mình nhập (nhật
   ký ghi rõ); cán bộ lưu trữ nhập thì phải do người khác ghi nhận.

Hồ sơ đã nộp lưu giữ nguyên thời hạn cũ. Muốn áp thời hạn mới cho hồ sơ cũ thì dùng chức năng sửa thời hạn, có ghi căn cứ.

## 3. Vận hành hằng ngày theo vai trò

Đăng nhập tại trang chủ. Theo cấu hình mặc định (sửa được trong `.env`): sai mật khẩu 5 lần thì tài khoản bị khóa tạm 15 phút; không thao
tác 30 phút thì phiên đăng nhập hết hạn. Trên điện thoại, dùng nút menu ở góc phải để mở các mục.

**Đơn vị (người lập hồ sơ, lãnh đạo đơn vị)**
- Nộp lưu: tạo đợt nộp lưu, thêm hồ sơ (M04), in M04 và M05 để ký, gửi lưu trữ.
- Khai thác: lập phiếu yêu cầu (M13), đánh dấu "lãnh đạo đã duyệt", gửi. Theo dõi trạng thái phiếu.
- Xem thông tin hồ sơ của đơn vị mình.

**Cán bộ lưu trữ**
- Tiếp nhận đợt nộp lưu: kiểm tra, đánh số hồ sơ, hoặc trả lại có lý do. Tải bản quét M04, M05 đã ký.
- Bàn giao nhập kho cho quản lý kho (M06, M07).
- Xét hủy: xem danh sách hồ sơ hết hạn, lập đợt (M16, M17), trình Hội đồng, ghi kết quả họp, quyết định, bàn giao,
  biên bản hủy (M18–M21).
- Hội đồng xét hủy: khi đợt đã trình, thêm từng thành viên và chọn tài khoản của người đó (chưa có tài khoản thì chỉ ghi
  họ tên, sau đó ghi ý kiến theo phiếu giấy). Đủ ý kiến thì bấm **Tổng hợp ý kiến vào biên bản**, in M18, ký, tải bản quét.
- Điều chuyển: lập đợt (sang đơn vị khác; sang hộp ở kho khác; ra kho, chi nhánh khác), gửi Lãnh đạo lưu trữ xác nhận.

**Người quản lý kho**
- Nhận nhập kho, xếp hồ sơ vào hộp/cặp/bìa hoặc để rời trên tầng kệ, ghi sổ M10. Di chuyển hộp khi đổi vị trí; đổi nơi đặt từng hồ sơ ở trang hồ sơ (ghi lý do).
- Khai thác: kiểm tra phiếu, giao tài liệu (M14, sổ M12), nhận lại và kiểm tra từng tờ, lập biên bản M15 khi hư hỏng
  hoặc mất.
- Kiểm kê: lập đợt theo kho hoặc giá, quét QR nhãn hộp, đánh dấu từng hồ sơ có, thiếu, hư hỏng hoặc thừa, kết thúc
  và in biên bản tổng hợp chênh lệch.

**Lãnh đạo lưu trữ**
- Duyệt phiếu khai thác, xác nhận điều chuyển. Người lập không tự xác nhận đợt của mình.
- Xem Thống kê, xuất Excel.

**Thành viên Hội đồng xét hủy** (QĐ 424 Điều 17): không cần giao vai trò. Người được gắn tài khoản vào Hội đồng của đợt nào
thì thấy mục **Hội đồng xét hủy**: xem danh mục M16, thuyết minh M17, đánh dấu hồ sơ đề nghị giữ lại kèm lý do rồi gửi ý
kiến; sửa được đến khi lưu trữ ghi kết quả họp. Đợt kết thúc thì hết quyền xem. Thư ký Hội đồng cũng tổng hợp được ý kiến.

**Kiểm tra kiểm soát:** xem kiểm kê, xét hủy, thống kê.

**Quản trị hệ thống:** quản lý tài khoản, vai trò, đơn vị. Xem nhật ký hệ thống và kiểm tra toàn vẹn nhật ký.
Không có quyền nghiệp vụ trên hồ sơ.

Nguyên tắc chung: hệ thống không cho xóa hồ sơ hay chứng từ. Nhập sai thì sửa (có ghi nhật ký), hoặc hủy nháp khi
còn ở bước lập. Mọi thao tác tạo, sửa, xuất dữ liệu đều được ghi vào nhật ký.

## 4. Việc định kỳ

| Tần suất | Việc | Người làm |
|---|---|---|
| Hằng ngày | Sao lưu tự động (Task Scheduler chạy `sao_luu.ps1`, hoặc cron chạy `sao_luu.sh`); xem `sao_luu.log` có dòng "Hoàn tất" | Quản trị |
| Hằng tháng | Kiểm tra bản sao lưu thứ hai tồn tại và đúng mã băm | Quản trị |
| Hằng quý | Chạy thử phục hồi vào CSDL tạm (mục 5), lập biên bản | Quản trị |
| Hằng quý | Trang Nhật ký → "Kiểm tra toàn vẹn" | Quản trị |
| Đầu năm | Xem danh sách hồ sơ hết thời hạn, lập đợt xét hủy nếu cần | Cán bộ lưu trữ |
| Theo kế hoạch | Kiểm kê định kỳ hoặc đột xuất | Quản lý kho |
| Theo kỳ báo cáo | Trang Thống kê: chọn kỳ, xuất Excel | Lãnh đạo lưu trữ, cán bộ lưu trữ |

QĐ 424 (Điều 27–29) yêu cầu 2 bản sao lưu độc lập, sao lưu hằng ngày và toàn bộ hằng tháng, kiểm tra định kỳ.
Hiện mỗi lần sao lưu đều là bản đầy đủ, nên đáp ứng cả hai mức.

## 5. Sao lưu và phục hồi

### 5.1. Sao lưu

```bash
SAO_LUU_DIR=/srv/sao_luu SAO_LUU_DICH_2=/mnt/o_thu_hai SAO_LUU_GIU_NGAY=400 scripts/sao_luu.sh
```

Mỗi lần chạy tạo thư mục `<ngày-giờ>` chứa:
- `csdl.dump`: toàn bộ CSDL;
- `media.tar.gz`: tệp đính kèm và bản quét;
- `SHA256SUMS`: mã băm để kiểm tra.

Thư mục không có `SHA256SUMS` là bản dở dang (máy tắt ngang khi đang sao lưu): không dùng, có thể xóa; kịch bản phục
hồi cũng từ chối thư mục đó. Mỗi lúc chỉ một lần sao lưu chạy; lần sau tự chờ lần trước xong.

Nếu có `SAO_LUU_DICH_2`, kịch bản chép sang nơi thứ hai rồi kiểm tra lại mã băm. Nếu có
`SAO_LUU_GPG_NGUOI_NHAN`, bản sao lưu được mã hóa bằng GPG; khóa giải mã phải cất giữ riêng.

Ví dụ lịch cron, chạy 22h30 hằng ngày: `30 22 * * * /srv/kho-hstl/scripts/sao_luu.sh`.

Trên Windows: `powershell -ExecutionPolicy Bypass -File scripts\sao_luu.ps1`, dùng cùng các biến trên. Bản
Windows không có mã hóa GPG, thay bằng BitLocker. Tệp `SHA256SUMS` cùng định dạng với bản Linux.

### 5.2. Phục hồi

Kịch bản phục hồi luôn tạo **CSDL mới**, không ghi đè CSDL đang chạy:

```bash
PG_ADMIN_USER=postgres scripts/phuc_hoi.sh /srv/sao_luu/20261202-224500 kho_hstl_phuc_hoi --media /srv/kho-hstl
```

Mật khẩu tài khoản quản trị PostgreSQL lấy từ pgpass (Linux: `~/.pgpass`; Windows:
`%APPDATA%\postgresql\pgpass.conf`, mục 1.3 bước 2). Với `--media X` (Windows: `-MediaDich X`), tệp đính kèm được
giải nén vào `X/media/...`; đặt `MEDIA_ROOT` theo đường dẫn đó khi chuyển sang CSDL mới.

Kịch bản làm lần lượt:
1. Kiểm tra mã băm.
2. Tạo CSDL mới; nếu bản sao lưu có extension thì tài khoản quản trị tạo trước.
3. Nạp dữ liệu bằng tài khoản ứng dụng, giải nén tệp đính kèm.
4. Kiểm tra toàn vẹn chuỗi băm nhật ký trên CSDL mới.

Khi đã kiểm tra đủ, đổi `DB_NAME` trong `.env` sang CSDL mới rồi khởi động lại ứng dụng.

Trên Windows:
```powershell
.\scripts\phuc_hoi.ps1 -Nguon D:\sao_luu\20261202-224500 -CsdlDich kho_hstl_phuc_hoi -MediaDich C:\kho-hstl-phuc-hoi
```

Mật khẩu của `PG_ADMIN_USER` khai báo trong `~/.pgpass` hoặc biến `PGPASSWORD`. Kịch bản không hỏi mật khẩu,
để không bị treo khi chạy tự động. Thiếu mật khẩu thì kịch bản dừng và báo lỗi.

### 5.3. Khi máy chủ hỏng

1. Chuẩn bị máy mới theo mục 1. Chưa chạy `tao_quan_tri`.
2. Chép bản sao lưu gần nhất (lấy từ nơi thứ hai nếu máy cũ không đọc được).
3. Chạy `phuc_hoi.sh` vào CSDL mới, đổi `DB_NAME`, khởi động.
4. Đăng nhập bằng tài khoản quản trị cũ, vào Nhật ký → "Kiểm tra toàn vẹn".
5. Thông báo người dùng: dữ liệu nhập sau thời điểm sao lưu cần nhập lại.

## 6. Sự cố thường gặp

| Hiện tượng | Xử lý |
|---|---|
| Quên mật khẩu | Quản trị: Người dùng → Đặt lại mật khẩu. Người dùng phải đổi mật khẩu ngay khi đăng nhập. |
| Sao lưu, phục hồi báo "Không kết nối được PostgreSQL" hoặc "password authentication failed" | Tệp pgpass thiếu hoặc sai mật khẩu (mục 1.3 bước 2). |
| Cài thư viện Python báo lỗi psycopg trên máy chip ARM | Dùng Python bản x64 (mục 1.3 bước 1). |
| Bị khóa do sai mật khẩu | Chờ 15 phút, hoặc liên hệ quản trị. |
| Báo "Thiếu quyền …" | Quản trị kiểm tra phân công vai trò. Lần bị từ chối được ghi nhật ký. |
| Không thấy hồ sơ của đơn vị khác | Đúng phân quyền: người dùng chỉ thấy hồ sơ đơn vị mình. |
| Kiểm tra toàn vẹn nhật ký báo dòng bị sửa | Không sửa gì thêm. Giữ nguyên máy, báo bộ phận an toàn thông tin, so với bản sao lưu gần nhất. |
| Sao lưu không có dòng "Hoàn tất" | Xem `sao_luu.log`: thường do hết dung lượng ổ hoặc sai mật khẩu CSDL. |

## 7. Trợ lý lưu trữ: hỏi bằng giọng nói (tùy chọn)

Trợ lý nhận giọng nói tiếng Việt bằng Vosk, chạy ngay trên máy chủ, không gửi âm thanh ra ngoài và không lưu âm thanh.
Chưa cài thì khung chat chỉ ẩn nút micro, mọi chức năng khác vẫn chạy.

1. Cài gói (đã có trong requirements.txt): `.\venv\Scripts\pip install -r requirements.txt`
2. Tải mô hình `vosk-model-vn-0.4.zip` (khoảng 78 MB, giấy phép Apache 2.0) từ trang mô hình của Vosk
   (alphacephei.com/vosk/models), giải nén vào `C:\kho-hstl\giong\` để có thư mục
   `C:\kho-hstl\giong\vosk-model-vn-0.4`. Muốn đặt chỗ khác thì khai báo `TRO_LY_MO_HINH_GIONG=<đường dẫn>` trong `.env`.
3. Khởi động lại ứng dụng. Lần đầu có người bấm micro, máy chủ nạp mô hình mất vài giây.

Trình duyệt chỉ cho dùng micro trên trang HTTPS mà máy tin chứng chỉ (máy khác trong mạng cần cài chứng chỉ gốc của Caddy,
giống như điện thoại). Đọc to câu trả lời dùng giọng tiếng Việt cài sẵn trên máy người dùng; Windows: Cài đặt > Thời gian
và ngôn ngữ > Giọng nói > Thêm giọng nói > Tiếng Việt.

### 7.1. Xếp hồ sơ lên kệ bằng câu nói

Người có quyền nhập kho nói hoặc gõ, ví dụ "xếp chứng từ kế toán năm 2010 số 123 lên dãy 1 kệ 2 tầng 3" hoặc
"đặt hồ sơ VH-KTNQ-CTKT-2010-0123 vào VH-D01-K02-T03". Trợ lý kiểm tra trước, đọc lại mã hồ sơ và nơi đặt nghe được,
và chỉ lưu khi bấm **Xác nhận** (nút có hiệu lực 5 phút). Mỗi lần lưu ghi nhật ký hệ thống.

- Hồ sơ đang trong kho: đổi nơi đặt trong cùng kho (như nút "Đổi nơi đặt" trên trang hồ sơ).
- Hồ sơ dữ liệu cũ đã nộp lưu nhưng chưa có vị trí: ghi nơi đặt và chuyển sang "Trong kho" (cần thêm quyền nhập dữ
  liệu cũ), đồng thời bỏ dòng "Chưa có vị trí..." trong điểm cần rà soát.
- Hồ sơ nộp lưu trên hệ thống chưa vào kho vẫn phải nhập kho qua đợt nhập kho (biên bản giao nhận).

### 7.2. Tra cứu nội dung QĐ 424

Trợ lý trích nguyên văn điều khoản của QĐ 424/QyĐ-HĐTV-VP (Quy định Hoạt động Lưu trữ), ví dụ "QĐ 424 điều 18" hoặc
"hủy tài liệu chậm nhất mấy ngày". Nội dung ở `apps/tro_ly/du_lieu/qd_424.json`, đọc tự động từ bản scan rồi sửa lỗi
chữ, nên câu trả lời luôn nhắc đối chiếu bản gốc khi trích dẫn chính thức. Thêm văn bản khác: đặt tệp JSON cùng cấu
trúc vào thư mục đó và khai báo trong `VAN_BAN` ở `apps/tro_ly/van_ban.py`.
