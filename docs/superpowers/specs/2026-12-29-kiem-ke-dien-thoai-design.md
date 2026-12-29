# Kiểm kê hồ sơ trên điện thoại: thiết kế

Anh Long duyệt cách làm ngày 29/12/2026 (thẻ quyết định trong luồng "Làm kiểm kê kho trên điện thoại").

## Mục đích
Kiểm kê kho nhanh bằng điện thoại: vào kho, quét QR liên tục, nhiều người cùng làm một đợt. Lời yêu cầu: "1 phần mềm
riêng để kiểm kê cho nhanh, điện thoại kết nối internet"; dữ liệu đưa lên: "tất cả dữ liệu".

## Ràng buộc
- Chi nhánh cấm dùng điện thoại truy cập phần mềm kho (15/12/2026). Phần mềm kho ở mạng nội bộ, không Internet.
- Vì vậy đây là một ứng dụng tách riêng. Hai bên chỉ trao đổi bằng TỆP do cán bộ chép qua máy tính.
- Kiểm kê chỉ ghi nhận kết quả, không tự sửa hồ sơ (nguyên tắc cũ, giữ nguyên).

## Các cách đã cân nhắc
1. **Trang web riêng trên Internet, trao đổi bằng tệp (đã chọn).** Android và iPhone đều dùng được, không cài đặt.
   Đổi lại phải chép tệp hai lượt và dữ liệu hồ sơ nằm trên Internet trong thời gian kiểm kê.
2. Ứng dụng Android chạy không mạng: không đưa dữ liệu lên Internet, nhưng không có iPhone, nhiều máy khó gộp.
3. Mở trang kiểm kê sẵn có qua Wi-Fi nội bộ: trái quy định hiện nay.

## Dữ liệu trong tệp đợt
Mỗi hồ sơ trong phạm vi đợt: mã, tiêu đề, hồ sơ số, đơn vị, thời gian, thời hạn, số tờ, đang cho mượn hay không; mỗi
hộp/tầng: mã, vị trí. Không gồm: tệp quét, mục lục văn bản, ghi chú, giấy tờ người mượn (không cần để nhận ra hồ sơ).

## Luồng
1. Phần mềm kho: trang đợt kiểm kê có nút "Xuất tệp cho điện thoại" (quyền thực hiện kiểm kê; có ghi nhật ký).
2. Trang kiểm kê: người quản lý đăng nhập bằng mật khẩu quản lý, tải tệp lên, nhận mã đợt và mã QR vào đợt.
3. Điện thoại: quét QR vào đợt hoặc gõ mã đợt, ghi họ tên. Danh sách tải hết về máy.
4. Quét liên tục. Mã hộp/tầng: chuyển sang hộp đó. Mã hồ sơ thuộc hộp đang kiểm: ghi "Có". Mã hồ sơ của hộp khác:
   hỏi "Ghi thừa ở đây" hay "Chuyển sang kiểm hộp kia", không tự quyết. Mã lạ: hỏi ghi thừa.
5. Không có nhãn: chọn tay Có / Hư hỏng / Thiếu; có nút "Còn lại: Có" và "Còn lại: Thiếu" (hỏi lại trước khi ghi).
   Hư hỏng phải ghi tình trạng. "Xong hộp này" chỉ được khi mọi hồ sơ đã có kết quả.
6. Mất sóng: thao tác xếp hàng trong máy, có mạng thì tự gửi; tắt mở lại không mất. Máy khác thấy kết quả sau vài giây.
7. Người quản lý xem tiến độ, tải tệp kết quả, đóng đợt, xóa đợt. Xóa chỉ được sau khi đóng đợt; chưa tải kết quả
   mới nhất thì phải gõ lại mã đợt.
8. Phần mềm kho: "Nạp kết quả từ điện thoại". Chỉ nạp hộp đã bấm "Xong"; nạp lại nhiều lần không sinh trùng; hộp đã
   kiểm trên máy tính thì không ghi đè. Ghi cả tên người kiểm và thời điểm trên điện thoại.

## Hai người cùng sửa
Kết quả là chuỗi thao tác, mỗi thao tác có mã riêng nên gửi lại không bị nhân đôi. Cùng một hồ sơ thì thao tác có giờ
sau thắng. Giờ điện thoại chạy nhanh bị kéo về giờ máy chủ.

## Bảo mật
HTTPS; mã đợt 10 ký tự ngẫu nhiên; mật khẩu quản lý tối thiểu 12 ký tự đặt trong biến môi trường; chặn thử sai liên
tục; đóng đợt là điện thoại hết quyền ngay; đợt bị đóng hoặc xóa thì máy xóa dữ liệu đã lưu. Trang báo không cho công cụ tìm
kiếm lập chỉ mục. Dữ liệu hồ sơ không ghi ra log.

## Không làm
Không tài khoản riêng từng người trên trang kiểm kê, không nối thẳng hai hệ thống, không chụp ảnh hồ sơ.

## Người làm tự quyết
Mã nguồn đặt ở thư mục `kiem_ke_online/` cùng repo, Django + PostgreSQL như phần mềm kho; đưa lên Render, CSDL Supabase
(dự án Supabase riêng, không dùng chung với dữ liệu bản web cũ).
