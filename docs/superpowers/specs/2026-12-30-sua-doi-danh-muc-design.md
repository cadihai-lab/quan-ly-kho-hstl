# Sửa đổi, bổ sung danh mục hồ sơ bằng tay: thiết kế

Yêu cầu 30/12/2026: "cho user quản trị được can thiệp và cập nhật, mình có thêm vb sửa đổi bổ sung thì làm sao, nhập bằng tay".
Anh Long chọn cách 2 ngày 30/12/2026 (thẻ quyết định trong luồng).

## Hiện trạng
Danh mục đã ban hành bị khóa ở ứng dụng và CSDL (trigger). Muốn đổi một dòng phải tạo danh mục mới và nhập lại cả tệp.
Bản nháp chỉ sửa được dòng có sẵn, không thêm hay bỏ dòng. Vai trò Quản trị hệ thống chỉ xem.

## Các cách đã cân nhắc
1. **Bản sửa đổi chép từ danh mục hiện hành, người khác xác nhận (đề xuất).** Giữ bản cũ; cần hai người.
2. **Như trên nhưng quản trị tự xác nhận (đã chọn):** nhanh, không ai soát thời hạn.
3. Sửa thẳng danh mục đang hiệu lực: phải gỡ khóa CSDL, mất bản đã ký để đối chiếu.

## Thiết kế
- Danh mục đang hiệu lực có nút "Lập bản sửa đổi, bổ sung": nhập số, ngày, người ký, hiệu lực của văn bản mới; hệ thống chép
  mọi nhóm và dòng sang một bản nháp, "thay thế" = danh mục cũ.
- Bản nháp: "Thêm dòng", "Sửa", "Bỏ" từng dòng. Nhóm chọn có sẵn hoặc gõ tên mới; nhóm hết dòng tự mất.
- Thời hạn gõ một ô như trong văn bản. Không phải "Vĩnh viễn" hoặc "N năm" thì phải đánh dấu xác nhận ghi khác.
- STT bỏ trống: xếp cuối nhóm, dòng sau dồn xuống. STT gõ trùng: chèn vào đó, dòng sau dồn xuống.
- Trang chi tiết có bảng "Thay đổi so với QĐ ...": thêm, sửa (cũ → mới), bỏ. So theo số ký hiệu; bỏ qua STT.
- Vai trò Quản trị hệ thống có thêm quyền danh_muc.quan_ly. Thêm danh_muc.ghi_nhan_ban_hanh và
  quyền mới danh_muc.tu_ghi_nhan (chỉ vai trò này có). Trang nhắc đang tự xác nhận; nhật ký ghi rõ.
- Hồ sơ đã gắn mục cũ giữ nguyên mục và thời hạn. Hồ sơ đang lập khi mở sửa thì chọn sẵn mục cùng số ký hiệu của bản mới.
- STT luôn liền nhau khi thêm, chuyển, bỏ dòng. Đổi tên nhóm được ở bản nháp.
- Mọi người đã nhập hoặc sửa bản nháp đều không được tự ghi nhận, trừ người có danh_muc.tu_ghi_nhan (cột nguoi_da_sua). Bản nháp đổi sau khi người ghi nhận mở
  trang thì phải xem lại (mã băm nội dung).
- Mọi thêm, sửa, bỏ vào nhật ký.

Ngoài phạm vi: tự áp thời hạn mới cho hồ sơ cũ; hẹn ngày tự có hiệu lực (chỉ cảnh báo khi chưa đến ngày).
