# Sao lưu dữ liệu trên phần mềm (thiết kế)

**Yêu cầu (29/12/2026):** "thêm chức năng backup dữ liệu trong user quản trị"; bổ sung "có thể sao lưu từng chi nhánh";
chọn trên thẻ: cho tải bản sao về máy quản trị, **phải nhập lại mật khẩu**.

## Mục tiêu
- Trang **Quản trị hệ thống > Sao lưu dữ liệu**: nút sao lưu ngay, danh sách bản sao, tải về.
- **Toàn hệ thống**: chạy đúng kịch bản đang dùng (`scripts/sao_luu.ps1` / `.sh`), nên phục hồi được bằng `phuc_hoi`.
- **Từng chi nhánh**: Excel để đọc, JSON đủ trường, tệp đính kèm, chỉ của chi nhánh đó.

## Không làm
- Phục hồi trên web; nạp ngược bản của một chi nhánh; xóa bản sao trên web; đổi lịch 17:30.

## Quy tắc
- Quyền mới `he_thong.sao_luu`, giao cho vai trò Quản trị hệ thống. Bản toàn hệ thống: chỉ phân công không giới hạn đơn vị.
  Quản trị giới hạn theo đơn vị: chỉ thấy, tạo, tải bản của chi nhánh nằm trọn trong phạm vi được giao.
- Nhập sai mật khẩu khi tải tính như đăng nhập sai (5 lần thì tạm khóa).
- Nhật ký ghi: người bắt đầu, kết quả, mỗi lần tải về.
- Mỗi lúc một lần sao lưu. Đang thực hành (kho thử) thì không sao lưu, không tải.
- Bản chi nhánh không chứa mật khẩu, mã bí mật, nhật ký hệ thống (nhật ký là một chuỗi băm chung, nằm ở bản toàn hệ thống).
- Danh mục hồ sơ là dữ liệu chung: có trong mọi bản chi nhánh.

## Cách làm đã cân nhắc
1. **(Chọn)** Chạy lại kịch bản có sẵn trong luồng nền của ứng dụng: một cách sao lưu duy nhất, đã thử phục hồi.
2. Viết lại bằng Python/dumpdata: không phục hồi được trigger, hai cách sao lưu phải bảo trì.
3. `pg_dump` cho từng chi nhánh: không khả thi, các chi nhánh chung bảng.
