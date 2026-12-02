# Quản lý kho lưu trữ hồ sơ tài liệu (Kho HSTL)

Ứng dụng web quản lý kho lưu trữ hồ sơ giấy và tài liệu điện tử cho Agribank Chi nhánh Khánh Hòa.
Giao diện co giãn, dùng được trên máy tính và điện thoại.

Căn cứ nghiệp vụ: QT 2719/QTr-NHNo-VP, QĐ 424/QyĐ-HĐTV-VP và QĐ 1876/QĐ-NHNo.KH-TH (Danh mục hồ sơ,
tài liệu lưu trữ của chi nhánh). Hệ thống **không** tự đặt thời hạn bảo quản hay quy trình: danh mục và thời
hạn được nhập theo quyết định của Giám đốc, có người khác đối chiếu rồi mới khóa.

## Trạng thái

| Giai đoạn | Nội dung | Trạng thái |
|---|---|---|
| 1. Nền tảng | Đăng nhập, đơn vị, vai trò, phân quyền theo phạm vi, nhật ký hệ thống, sao lưu | Đã gộp |
| 2. Danh mục và kho | Danh mục hồ sơ và thời hạn bảo quản (phiên bản, ghi nhận ban hành), cây vị trí kho, sức chứa, hộp/cặp, nhãn M08 có QR | **Đang xem xét** |
| 3–7 | Hồ sơ và nhập kho, tra cứu và khai thác, thời hạn và hủy, số hóa/kiểm kê/điều chuyển, báo cáo | Chưa làm |

## Công nghệ

Python 3.12+ · Django 5.2 LTS · PostgreSQL 14+ · Bootstrap 5.3 (đóng gói sẵn trong `static/vendor`, không cần Internet).

## Cấu trúc

```
config/            cấu hình Django
apps/to_chuc/      đơn vị (cây chi nhánh, phòng, PGD, tổ)
apps/tai_khoan/    người dùng, vai trò, quyền, phân công; đăng nhập, khóa tạm
apps/nhat_ky/      nhật ký hệ thống chỉ ghi thêm, có chuỗi băm
apps/danh_muc/     danh mục hồ sơ và thời hạn bảo quản theo quyết định của Giám đốc
apps/kho/          kho, phòng, giá, kệ, ngăn; hộp/cặp; di chuyển; nhãn M08
du_lieu/           danh_muc_qd1876.csv (chép từ bản quét QĐ 1876, cần đối chiếu)
templates/ static/ giao diện
scripts/           sao_luu.sh, phuc_hoi.sh
tests/             kiểm thử tự động
```

## Cài đặt (máy phát triển)

```bash
python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # sửa DJANGO_SECRET_KEY, DB_PASSWORD...; đặt DJANGO_DEBUG=1 khi phát triển

# Tạo CSDL (chạy bằng tài khoản quản trị PostgreSQL)
sudo -u postgres psql -c "CREATE ROLE kho_hstl_app LOGIN PASSWORD 'doi-mat-khau' CREATEDB"
sudo -u postgres createdb -O kho_hstl_app kho_hstl

python manage.py migrate
python manage.py tao_quan_tri --ten-dang-nhap quantri --ho-ten "Quản trị hệ thống" \
    --ma-don-vi CN-KH --ten-don-vi "Agribank Chi nhánh Khánh Hòa"
python manage.py runserver
```

`python manage.py tao_du_lieu_thu` tạo đơn vị và tài khoản **giả** để thử (chỉ chạy khi DEBUG=1).
Không dùng dữ liệu khách hàng thật để thử nghiệm.

## Phân quyền

- Quyền = **vai trò × phạm vi đơn vị × thời hạn** (bảng Phân công). Phạm vi trống nghĩa là toàn chi nhánh.
- Cờ `is_superuser` của Django **không** mang quyền nghiệp vụ. Không có trang Django admin.
- Không ai tự giao hay tự kết thúc vai trò của chính mình; không tự khóa tài khoản của mình.
- Quản trị hệ thống, Lãnh đạo đơn vị lưu trữ và Kiểm tra kiểm soát được xem nhật ký (chi nhánh xác nhận
  02/12/2026).
- Không xóa đơn vị, người dùng, vai trò, phân công: chỉ ngừng hoạt động, khóa, hoặc kết thúc.
- Đăng nhập sai 5 lần thì tạm khóa 15 phút; phiên hết hạn sau 30 phút không thao tác; tài khoản mới và
  mật khẩu do quản trị đặt lại phải đổi ở lần đăng nhập kế tiếp (các số này chỉnh trong `.env`).

## Danh mục hồ sơ và thời hạn bảo quản

Mỗi quyết định ban hành danh mục là một **phiên bản**:

1. Cán bộ lưu trữ tạo bản nháp (số, ngày quyết định, người ký, ngày hiệu lực, danh mục bị thay thế, bản quét PDF).
2. Nhập tệp `.xlsx` hoặc `.csv` (cột `stt, ma, nhom, ten, thoi_han, ghi_chu`). Kiểm tra hết tệp, có một lỗi thì
   không nhập dòng nào; nhập lại sẽ thay toàn bộ bản nháp.
3. Người **khác** người nhập liệu (Lãnh đạo đơn vị lưu trữ hoặc Người có thẩm quyền) đối chiếu với bản giấy rồi
   bấm "Ghi nhận ban hành". Danh mục bị khóa ở cả ứng dụng và CSDL (trigger); danh mục bị thay thế chuyển sang
   "Hết hiệu lực" nhưng vẫn giữ nguyên để hồ sơ đã gắn giữ thời hạn cũ.

Thời hạn được nhận dạng: "Vĩnh viễn", "N năm" (từ 2 đến 70 năm theo QĐ 424 Điều 9). Ghi khác được giữ nguyên văn và
đánh dấu "xem xét riêng"; QĐ 1876 có 2 dòng như vậy: 101 ("Đến khi văn bản hết hiệu lực thi hành") và 1513
("Lưu trữ dữ liệu giám sát tối thiểu 90 ngày").

`du_lieu/danh_muc_qd1876.csv`: 256 dòng, 23 nhóm, chép tay từ bản quét QĐ 1876 ngày 20/7/2026. **Phải đối chiếu
với bản giấy trước khi ghi nhận ban hành.** Lưu ý dòng 211 trong quyết định ghi số ký hiệu "2016" (nằm giữa 2105 và
2106), đã giữ đúng như văn bản.

## Kho, hộp và nhãn

- Cây vị trí: Kho › Phòng › Giá › Kệ › Ngăn. Kho là cấp gốc, có đơn vị quản lý (để phân phạm vi) và tên phông.
- Mã vị trí và số hộp do người dùng nhập (chi nhánh chưa có quy ước); hệ thống chặn trùng, không phân biệt hoa thường.
- Sức chứa tính theo **số hộp**, đặt ở cấp bất kỳ; khi thêm hoặc chuyển hộp, hệ thống kiểm tra cấp đó và mọi cấp
  trên. (Mét giá có thể bổ sung sau nếu cần.)
- Đổi vị trí hộp chỉ qua chức năng Di chuyển (bắt buộc lý do); lịch sử di chuyển chỉ ghi thêm, chặn sửa xóa ở CSDL.
- Không xóa vị trí, hộp: chỉ ngừng sử dụng. Không ngừng được vị trí đang còn hộp.
- Nhãn M08 (QT 2719): 120 × 90 mm gồm tên phông, tên kho, tên đơn vị, HỘP SỐ (hoặc CẶP SỐ), từ hồ sơ số, đến hồ sơ
  số; thêm mã QR chứa **chỉ số hộp**. Nhập hoặc quét số hộp vào ô tìm kiếm ở trang Hộp sẽ mở thẳng hộp đó.

## Nhật ký hệ thống

Ghi: đăng nhập/xuất, đăng nhập sai, tạm khóa, đổi/đặt lại mật khẩu, bị từ chối quyền, mọi lần tạo và sửa
đơn vị, người dùng, vai trò, phân công (giá trị trước và sau; không bao giờ ghi mật khẩu).

Chống sửa xóa bằng 3 lớp:
1. Ứng dụng chặn sửa và xóa.
2. Trigger PostgreSQL chặn UPDATE, DELETE, TRUNCATE trên bảng nhật ký.
3. Chuỗi băm SHA-256: mỗi dòng chứa mã băm dòng trước. Nếu ai có quyền chủ bảng tắt trigger để sửa hay xóa,
   lệnh `python manage.py kiem_tra_nhat_ky` (hoặc nút "Kiểm tra toàn vẹn") sẽ chỉ ra dòng bị sửa.

## Triển khai thật (lưu ý)

- `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` ngẫu nhiên dài, chạy sau HTTPS (Nginx + Gunicorn), `collectstatic`.
- **Tách 2 tài khoản PostgreSQL**: một tài khoản chủ sở hữu bảng chỉ dùng khi chạy `migrate`; ứng dụng chạy
  bằng tài khoản chỉ có SELECT/INSERT/UPDATE (không DELETE trên bảng nhật ký, không là chủ bảng), để không
  tắt được trigger. Kịch bản phân quyền cụ thể sẽ làm khi chi nhánh xác nhận hạ tầng máy chủ.
- Hiện tại (02/12/2026) máy chủ đặt **tạm trên máy tính cá nhân** và cần truy cập bằng điện thoại từ ngoài mạng nội
  bộ. Các rủi ro cần xử lý trước khi đưa dữ liệu thật vào:
  - Dữ liệu ngân hàng nằm trên máy cá nhân: cần mã hóa ổ đĩa, tài khoản máy có mật khẩu, khóa màn hình, phần mềm
    diệt virus, và chấp thuận của bộ phận CNTT/an toàn thông tin chi nhánh.
  - Mở truy cập từ Internet vào máy cá nhân là rủi ro lớn nhất: không mở cổng trực tiếp; nếu buộc phải dùng ngoài
    mạng, đi qua VPN của chi nhánh hoặc giải pháp được CNTT duyệt, luôn có HTTPS.
  - Máy tắt hoặc hỏng thì hệ thống ngừng: sao lưu phải chép sang một nơi khác máy đó (`SAO_LUU_DICH_2`).
  - Khi chuyển lên máy chủ chính thức: sao lưu, phục hồi vào máy mới bằng `phuc_hoi.sh`, kiểm tra nhật ký.

## Sao lưu và phục hồi

QĐ 424 (Đ27–29) yêu cầu 2 bản sao lưu độc lập, sao lưu hằng ngày và toàn bộ hằng tháng, kiểm tra định kỳ hằng quý.

```bash
# Sao lưu: CSDL + media + SHA256SUMS; tùy chọn mã hóa GPG và chép sang nơi thứ hai
SAO_LUU_DIR=/srv/sao_luu SAO_LUU_DICH_2=/mnt/o_thu_hai SAO_LUU_GIU_NGAY=400 scripts/sao_luu.sh

# Phục hồi vào CSDL MỚI (không ghi đè CSDL đang chạy), rồi tự kiểm tra chuỗi băm nhật ký
PG_ADMIN_USER=postgres scripts/phuc_hoi.sh /srv/sao_luu/20261202-031410 kho_hstl_phuc_hoi --media /srv/kho-hstl
```

Ví dụ cron: `30 22 * * * /srv/kho-hstl/scripts/sao_luu.sh`. Hiện bản sao lưu là bản đầy đủ mỗi lần
(CSDL nhỏ ở giai đoạn đầu); sao lưu gia tăng cho tệp số hóa sẽ làm ở giai đoạn số hóa. Mỗi quý nên chạy
thử `phuc_hoi.sh` vào CSDL tạm và lưu biên bản.

## Kiểm thử

```bash
python manage.py test tests
```

Tài khoản PostgreSQL cần quyền CREATEDB để tạo CSDL thử. Không dùng TransactionTestCase vì bảng nhật ký chặn TRUNCATE.

| Nhóm | Ca kiểm thử |
|---|---|
| Đăng nhập | đăng nhập đúng có ghi nhật ký; sai 5 lần bị tạm khóa kể cả khi sau đó nhập đúng; hết hạn khóa đăng nhập lại được; tên không tồn tại vẫn ghi nhật ký; bắt buộc đổi mật khẩu |
| Phân quyền | superuser không có quyền nghiệp vụ; phạm vi gồm đơn vị cấp dưới; quản trị không xem nhật ký; ngoài phạm vi bị 403 và ghi nhật ký; danh sách chỉ trong phạm vi; người không quyền bị 403; không tự giao vai trò; kết thúc phân công mất quyền ngay; phân công hết hạn; không tự khóa mình |
| Không xóa | đơn vị, người dùng, vai trò, phân công không xóa được; cây đơn vị không tạo vòng |
| Nhật ký | ứng dụng chặn sửa/xóa; trigger CSDL chặn UPDATE/DELETE/TRUNCATE; chuỗi băm phát hiện dòng bị sửa và bị xóa; ghi thay đổi trước/sau, không có mật khẩu; ghi đổi quyền vai trò; trang nhật ký cho Kiểm tra kiểm soát |
| Giao diện | các trang quản trị hiển thị; tạo người dùng bắt đổi mật khẩu; không tạo người dùng ngoài phạm vi |
| Danh mục | nhận dạng thời hạn; nhập CSV, XLSX; một lỗi thì không nhập dòng nào (trùng mã, ngoài 2–70 năm); thiếu cột; tệp QĐ 1876 kèm theo hợp lệ (256 dòng, 23 nhóm, 52 vĩnh viễn, 2 dòng khác); người không quyền bị 403; người nhập không tự ghi nhận; phải xác nhận đã đối chiếu; khóa sau ban hành ở ứng dụng và CSDL; phiên bản mới thay thế phiên bản cũ; ràng buộc số năm; trang hiển thị và tìm kiếm; chỉ nhận PDF |
| Kho | kho gốc tự tính; cây không vòng, kho là gốc, chặn trùng mã; sức chứa tính cả cấp dưới; di chuyển trong cùng giá đầy vẫn được; vào giá đầy bị chặn, bắt buộc lý do; lịch sử không sửa xóa được; phạm vi theo đơn vị quản lý kho; quét số hộp mở thẳng hộp; nhãn M08 có QR, loại hộp ngoài phạm vi, ghi nhật ký in nhãn; các trang kho; không ngừng vị trí còn hộp |
