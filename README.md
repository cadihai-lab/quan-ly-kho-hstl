# Quản lý kho lưu trữ hồ sơ tài liệu (Kho HSTL)

Ứng dụng web quản lý kho lưu trữ hồ sơ giấy và tài liệu điện tử cho Agribank Chi nhánh Khánh Hòa.
Giao diện co giãn, dùng được trên máy tính và điện thoại.

Căn cứ nghiệp vụ: QT 2719/QTr-NHNo-VP và QĐ 424/QyĐ-HĐTV-VP. Hệ thống **không** tự đặt thời hạn
bảo quản hay quy trình: các danh mục này do đơn vị lưu trữ nhập và phê duyệt (từ giai đoạn 2).

## Trạng thái

| Giai đoạn | Nội dung | Trạng thái |
|---|---|---|
| 1. Nền tảng | Đăng nhập, đơn vị, vai trò, phân quyền theo phạm vi, nhật ký hệ thống, sao lưu | **Đang xem xét** |
| 2–7 | Danh mục và thời hạn, kho và vị trí, nộp lưu, khai thác, kiểm kê và tiêu hủy, số hóa và báo cáo | Chờ tài liệu của chi nhánh |

## Công nghệ

Python 3.12+ · Django 5.2 LTS · PostgreSQL 14+ · Bootstrap 5.3 (đóng gói sẵn trong `static/vendor`, không cần Internet).

## Cấu trúc

```
config/            cấu hình Django
apps/to_chuc/      đơn vị (cây chi nhánh, phòng, PGD, tổ)
apps/tai_khoan/    người dùng, vai trò, quyền, phân công; đăng nhập, khóa tạm
apps/nhat_ky/      nhật ký hệ thống chỉ ghi thêm, có chuỗi băm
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
- Vai trò Quản trị hệ thống **không** có quyền xem nhật ký (tách nhiệm vụ). Lãnh đạo đơn vị lưu trữ và
  Kiểm tra kiểm soát được xem.
- Không xóa đơn vị, người dùng, vai trò, phân công: chỉ ngừng hoạt động, khóa, hoặc kết thúc.
- Đăng nhập sai 5 lần thì tạm khóa 15 phút; phiên hết hạn sau 30 phút không thao tác; tài khoản mới và
  mật khẩu do quản trị đặt lại phải đổi ở lần đăng nhập kế tiếp (các số này chỉnh trong `.env`).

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
- Hạ tầng (máy chủ, mạng nội bộ, truy cập từ điện thoại ngoài mạng) **chưa được xác nhận**.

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
