# Chương trình kiểm kê hồ sơ trên điện thoại

Chương trình riêng, mã nguồn ở `kiem_ke_online/`. Không nằm trong phần mềm Quản lý kho HSTL và không sửa gì phần mềm đó;
chỉ dùng dữ liệu kho hiện tại, lấy ra bằng một tệp.

> **Trạng thái kiểm thử (29/12/2026):** đã chạy trên máy phát triển: kiểm thử máy chủ (PostgreSQL 16), cả vòng trên
> Chromium giả lập hai điện thoại (camera giả đọc mã QR, mất mạng, đóng đợt), gói thử 7.392 hồ sơ. **Chưa chạy** trên
> Render, Supabase, trên điện thoại thật, với nhãn QR in thật và với dữ liệu kho thật.

> **Dữ liệu ra Internet:** tệp có tiêu đề hồ sơ, có thể gồm tên khách hàng. Anh Long quyết định đưa đủ dữ liệu lên
> ngày 29/12/2026. Kiểm xong thì tải kết quả, đóng rồi xóa đợt, và xóa tệp `.json` trên máy tính.

## Cài lên điện thoại (mỗi máy một lần)

- **iPhone:** mở địa chỉ trang kiểm kê bằng Safari, bấm nút Chia sẻ, chọn **Thêm vào MH chính**.
- **Android:** mở bằng Chrome, bấm **Cài ứng dụng** (hoặc nút ba chấm > Cài ứng dụng).

Từ đó mở bằng biểu tượng **Kiểm kê**, bấm **Quét mã QR vào đợt**. Trên iPhone, ứng dụng đã cài và trang trong Safari giữ
dữ liệu riêng nhau: cài trước rồi hãy vào đợt trong ứng dụng, đừng kiểm nửa chừng trong Safari rồi chuyển sang.
Không cài cũng dùng được: mở thẳng trên trình duyệt.

## Mỗi lần kiểm kê

1. **Lấy dữ liệu:** trên máy chủ kho, bấm đúp `LAY_DU_LIEU_KHO.bat` (để cùng thư mục với `lay_du_lieu_kho.py`). Mỗi kho ra
   một tệp trong thư mục `DU_LIEU_KIEM_KE`. Phần mềm kho cài ở chỗ khác `C:\kho-hstl` thì sửa dòng `set "KHO=..."`.
2. **Mở đợt:** trên máy tính có Internet, mở trang kiểm kê, thêm `/quan-ly/`, nhập mật khẩu quản lý, đặt tên đợt, chọn tệp.
3. **Vào đợt:** người kiểm mở ứng dụng, bấm **Quét mã QR vào đợt** và quét mã trên màn hình (hoặc gõ mã đợt), ghi họ tên. Vào đợt ở nơi
   có mạng; sau đó vào kho mất sóng vẫn kiểm được.
4. **Kiểm:** bấm **Quét mã**. Quét nhãn hộp/tầng kệ để chọn chỗ, rồi quét từng hồ sơ. Khung camera viền xanh là đã ghi
   Có; viền cam là cần xem lại. Hồ sơ chưa có nhãn thì bấm Có, Hư hỏng, Thiếu trong danh sách. Hết hộp thì bấm **Xong**.
5. **Kết thúc:** đợi mọi điện thoại hiện "Đã gửi hết", bấm **Tải kết quả Excel**, **Đóng đợt**, rồi **Xóa đợt khỏi Internet**.

Dữ liệu là ảnh chụp lúc lấy tệp. Hồ sơ nhập kho, chuyển chỗ sau đó không có trong đợt.
Hồ sơ đã nộp lưu nhưng chưa có vị trí trong phần mềm kho không có trong tệp; gặp thì ghi thừa.

## Đưa lên Internet (làm một lần)

1. Trên Render: New > Blueprint, chọn kho `quan-ly-kho-hstl`, ghi **Blueprint Path** là `kiem_ke_online/render.yaml`, bấm
   Apply. Render tự tạo trang web và CSDL, tự nối hai bên, tự sinh mật khẩu; không phải nhập gì.
2. Mật khẩu trang quản lý: mở dịch vụ `kiem-ke-ho-so` > **Environment** > `KK_MAT_KHAU_QUAN_LY`, bấm hình con mắt để xem.
   Muốn dễ gõ hơn thì sửa thành mật khẩu tự đặt, ít nhất 12 ký tự.
3. Dùng một tệp nhỏ thử trước với một điện thoại.

Gói miễn phí:
- 15 phút không ai dùng thì máy ngủ, lần mở sau chờ khoảng 1 phút.
- **CSDL hết hạn sau 30 ngày kể từ ngày tạo, không có sao lưu.** Kiểm xong trong thời gian đó và tải Excel về. Đợt kiểm kê
  sau thì tạo lại CSDL. Muốn dùng lâu dài thì nâng CSDL lên gói trả phí, hoặc tạo dự án Supabase riêng (tắt Data API) rồi
  thay `KK_DATABASE_URL` bằng chuỗi Session pooler.

## Khi có sự cố

- **Điện thoại báo "chưa gửi":** đừng bấm Rời đợt, đừng xóa dữ liệu trình duyệt. Ra chỗ có mạng, để trang mở.
- **Đóng đợt khi còn máy chưa gửi:** bấm **Mở lại đợt**, trên máy đó bấm **Thử gửi lại**.
- **Không mở được camera:** cho phép Camera trong cài đặt trang của trình duyệt; hoặc gõ mã.
- **Hai người cùng kiểm một hồ sơ:** kết quả ghi sau được giữ.
- **Hộp đã ghi "không tìm thấy" nhưng sau đó tìm được:** cứ mở hộp và quét hồ sơ như thường, ghi chú cũ tự hủy.
- **Hiện "Đang kiểm ở thẻ khác":** trang đang mở ở hai thẻ trình duyệt. Dùng thẻ mới, hoặc bấm **Dùng thẻ này**.
- **Quên hoặc lộ mật khẩu quản lý:** đổi `KK_MAT_KHAU_QUAN_LY` trên Render; mọi phiên cũ hết hiệu lực.

## Chạy và kiểm thử trên máy phát triển

```bash
cd kiem_ke_online
export KK_DEBUG=1 KK_DATABASE_URL=postgresql://user:mat_khau@127.0.0.1:5432/kiem_ke
python manage.py test                       # máy chủ
python manage.py migrate && python manage.py runserver 8099 --noreload
node tests/thu_dien_thoai.js http://127.0.0.1:8099   # hai điện thoại giả lập (cần Playwright)
node tests/thu_tinh_huong.js http://127.0.0.1:8099   # hai thẻ, đồng hồ lệch, đóng đợt lúc đang hỏi...
cd .. && python manage.py test tests.test_lay_du_lieu_kiem_ke   # lấy dữ liệu kho
```
