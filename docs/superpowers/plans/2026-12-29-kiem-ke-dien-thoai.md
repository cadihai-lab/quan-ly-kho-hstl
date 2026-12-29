# Kiểm kê trên điện thoại Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ứng dụng web riêng để nhiều điện thoại quét QR kiểm kê, dữ liệu lấy từ phần mềm kho bằng tệp.

**Architecture:** Một kịch bản chỉ đọc lấy dữ liệu kho ra tệp JSON; phần mềm kho không bị sửa. `kiem_ke_online/` là một dự án Django nhỏ lưu gói JSON
và nhật ký thao tác (SuKien) có số thứ tự trong đợt; trạng thái luôn tính lại từ chuỗi thao tác, bằng cùng một quy tắc ở Python và JS.

**Tech Stack:** Django 5.2.8, PostgreSQL, WhiteNoise, Waitress, segno, JS thuần, IndexedDB, service worker, jsQR có sẵn.

**Spec:** docs/superpowers/specs/2026-12-29-kiem-ke-dien-thoai-design.md

## Global Constraints
- Giao diện tiếng Việt, màu #AE1C3F / #FFDD00; không tải gì từ Internet ngoài chính trang đó.
- Dữ liệu thử tự đặt, không dùng dữ liệu khách hàng.
- Tệp dữ liệu: `{"dinh_dang":"kiem-ke/du-lieu-kho","phien_ban":1,"kho":{ma,ten,lay_luc},"hop":[{id,ma,vi_tri,de_roi,ho_so:[{id,ma,tieu_de,so,don_vi,thoi_gian,thoi_han,so_to,dang_muon}]}]}`
- Kết quả: Excel, trang "Tổng hợp", "Chênh lệch", "Chi tiết", "Hộp, tầng kệ".
- Thao tác: `{id: uuid, luc: ms, loai: "HS"|"HOP"|"THUA"|"XOA_THUA", khoa, d}`; HS khoa=id dòng, d={kq,ghi_chu}; HOP khoa=id hộp,
  d={xong,khong_tim_thay,sai_vi_tri,tinh_trang}; THUA khoa=uuid, d={hop,ma,mo_ta,ghi_chu}; XOA_THUA khoa=uuid của THUA, d={}.
- Quy tắc gộp: cùng (loai nhóm, khoa) lấy (luc, id) lớn nhất; THUA và XOA_THUA cùng nhóm.

## Review Focus
1. Tiêu đề bắt đầu bằng "=" trong Excel kết quả: hiện là chữ, không thành công thức. (Task 2)
2. Gửi lại cùng thao tác khi mất phản hồi: không nhân đôi. (Task 2)
3. Hai máy ghi cùng lúc: máy khác không bỏ sót thao tác nào khi hỏi "có gì mới từ số N". (Task 2)
4. Tiêu đề hồ sơ chứa ký tự HTML: hiện nguyên văn, không chạy. (Task 3)
5. Đóng đợt khi điện thoại còn thao tác chưa gửi: báo rõ số thao tác chưa gửi, không lặng lẽ xóa. (Task 3)

### Task 1: Lấy dữ liệu kho (chỉ đọc)
**Files:** Create `kiem_ke_online/lay_du_lieu_kho.py`, `kiem_ke_online/LAY_DU_LIEU_KHO.bat`, `tests/test_lay_du_lieu_kiem_ke.py`.
**Produces:** `du_lieu_kho(kho) -> dict`; dòng lệnh `lay_du_lieu_kho.py <thư mục phần mềm kho> <thư mục lưu>`.
- [ ] Kiểm thử: đủ hộp, tầng để rời, tiêu đề; không có ghi chú; bỏ kho khác, hồ sơ chưa vào kho; chạy cả dòng lệnh ở phiên chỉ đọc.
- [ ] Chạy thấy trượt, viết code, chạy đạt, commit.

### Task 2: Máy chủ trang kiểm kê
**Files:** Create `kiem_ke_online/{manage.py,chay.py,requirements.txt}`, `kiem_ke_online/kkdt/{settings,urls,wsgi,models,goi,views_quan_ly,views_may,migrations/0001_initial}.py`, templates quản lý, `kiem_ke_online/tests/test_may_chu.py`.
**Produces:** `goi.kiem_tra_goi(d) -> dict`, `goi.ghi_su_kien(dot_id, nguoi, ds) -> int`, `goi.trang_thai(dot) -> dict`, `goi.ket_qua(dot) -> dict`;
`POST /api/vao/ {ma,ten} -> {the,ten}`; `GET /api/goi/ -> {dot,hop,seq:0}`; `POST /api/dong-bo/ {tu,su_kien} -> {seq,su_kien:[...]}`. Thẻ ở header `X-The`. Đợt đóng: 410; thẻ sai: 401.
- [ ] Viết kiểm thử: vào đợt, thử sai bị chặn, gửi trùng, thứ tự seq, hai kết nối ghi đồng thời, giờ tương lai bị kéo về, thao tác sai hình dạng 400 không ghi phần nào, đóng đợt 410, trang quản lý đòi mật khẩu, xóa cần đóng đợt, tệp kết quả khớp quy tắc gộp.
- [ ] Chạy thấy trượt, viết code, chạy đạt, commit.

### Task 3: Màn hình điện thoại
**Files:** Create `kiem_ke_online/static/kk/{gop.js,kho_may.js,quet.js,ung_dung.js,kk.css}`, `templates/may.html`, `templates/sw.js`, `kiem_ke_online/tests/thu_dien_thoai.js` (Playwright).
- [ ] Viết kịch bản Playwright: vào đợt, quét (gọi hàm xử lý mã), mất mạng rồi có mạng, tải lại trang khi mất mạng, hai điện thoại cùng đợt, tiêu đề chứa `<img onerror>`, đóng đợt khi còn thao tác chưa gửi.
- [ ] Viết code, chạy đạt, chụp hình, commit.

### Task 4: Cả vòng, tài liệu, rà soát
- [ ] Vòng đầy đủ: tệp lấy từ phần mềm kho, điện thoại kiểm, Excel đúng số.
- [ ] `docs/KIEM_KE_DIEN_THOAI.md` (cài đặt, cách dùng), chạy cả hai bộ kiểm thử, rà soát độc lập, mở PR.

## Điều chỉnh khi làm
- Thao tác sai hình dạng: máy chủ từ chối riêng thao tác đó và trả mã trong `tu_choi`, vẫn nhận các thao tác khác. Nếu từ chối
  cả lô (400) thì hàng đợi trên điện thoại sẽ kẹt mãi.
- `dong-bo` trả thêm `gio` (giờ máy chủ, ms) để điện thoại tự bù lệch giờ, và `con` khi còn thao tác chưa gửi hết.
