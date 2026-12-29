# Kiểm kê trên điện thoại Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ứng dụng web riêng để nhiều điện thoại quét QR kiểm kê, trao đổi tệp với phần mềm kho.

**Architecture:** Phần mềm kho xuất tệp JSON của đợt và nạp tệp kết quả. `kiem_ke_online/` là một dự án Django nhỏ lưu gói JSON
và nhật ký thao tác (SuKien) có số thứ tự trong đợt; trạng thái luôn tính lại từ chuỗi thao tác, bằng cùng một quy tắc ở Python và JS.

**Tech Stack:** Django 5.2.8, PostgreSQL, WhiteNoise, Waitress, segno, JS thuần, IndexedDB, service worker, jsQR có sẵn.

**Spec:** docs/superpowers/specs/2026-12-29-kiem-ke-dien-thoai-design.md

## Global Constraints
- Giao diện tiếng Việt, màu #AE1C3F / #FFDD00; không tải gì từ Internet ngoài chính trang đó.
- Dữ liệu thử tự đặt, không dùng dữ liệu khách hàng.
- Tệp đợt: `{"dinh_dang":"kho-hstl/dot-kiem-ke","phien_ban":1,"dot":{id,ten,loai,pham_vi,ngay_tao},"hop":[{id,ma,vi_tri,de_roi,ho_so:[{id,ma,tieu_de,so,don_vi,thoi_gian,thoi_han,so_to,dang_muon}]}]}`
- Tệp kết quả: `{"dinh_dang":"kho-hstl/ket-qua-kiem-ke","phien_ban":1,"dot":{id,ngay_tao},"hop":[{id,xong,khong_tim_thay,sai_vi_tri,tinh_trang,nguoi,luc,ho_so:[{id,kq,ghi_chu}],thua:[{ma,mo_ta,ghi_chu}]}]}`
- Thao tác: `{id: uuid, luc: ms, loai: "HS"|"HOP"|"THUA"|"XOA_THUA", khoa, d}`; HS khoa=id dòng, d={kq,ghi_chu}; HOP khoa=id hộp,
  d={xong,khong_tim_thay,sai_vi_tri,tinh_trang}; THUA khoa=uuid, d={hop,ma,mo_ta,ghi_chu}; XOA_THUA khoa=uuid của THUA, d={}.
- Quy tắc gộp: cùng (loai nhóm, khoa) lấy (luc, id) lớn nhất; THUA và XOA_THUA cùng nhóm.

## Review Focus
1. Tệp kết quả của đợt khác, hoặc của CSDL khác trùng số đợt: phải từ chối. (Task 1)
2. Gửi lại cùng thao tác khi mất phản hồi: không nhân đôi. (Task 2)
3. Hai máy ghi cùng lúc: máy khác không bỏ sót thao tác nào khi hỏi "có gì mới từ số N". (Task 2)
4. Tiêu đề hồ sơ chứa ký tự HTML: hiện nguyên văn, không chạy. (Task 3)
5. Đóng đợt khi điện thoại còn thao tác chưa gửi: báo rõ số thao tác chưa gửi, không lặng lẽ xóa. (Task 3)

### Task 1: Phần mềm kho xuất và nạp tệp
**Files:** Create `apps/kiem_ke/dien_thoai.py`, `apps/kiem_ke/migrations/0004_nguoi_kiem_dien_thoai.py`, `tests/test_kiem_ke_dien_thoai.py`;
Modify `apps/kiem_ke/{models,views,urls}.py`, `templates/kiem_ke/dot_chi_tiet.html`.
**Produces:** `xuat_goi(dot) -> dict`; `nap_ket_qua(dot, nguoi_dung, du_lieu: dict) -> dict` (khóa `da_nap`, `chua_xong`, `bo_qua`: danh sách mã; `thua`: số);
`HopKiemKe.nguoi_kiem_dien_thoai`; URL `kiem_ke_xuat_dien_thoai` (POST), `kiem_ke_nap_dien_thoai` (POST, trường `tep`).
- [ ] Viết kiểm thử: gói đủ hộp, tầng để rời, tiêu đề; không có ghi chú hồ sơ; nạp ghi Có/Thiếu/Hư hỏng/Thừa, tên và giờ; hộp chưa xong bị bỏ qua;
  nạp hai lần không trùng thừa; hộp đã kiểm trên máy tính không bị ghi đè; sai đợt, sai `ngay_tao`, sai định dạng, id lạ đều báo lỗi và không ghi gì; đợt đã kết thúc từ chối; người thiếu quyền 403; xuất có nhật ký.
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
- [ ] Vòng đầy đủ: gói từ phần mềm kho, điện thoại kiểm, kết quả nạp lại đúng số.
- [ ] `docs/KIEM_KE_DIEN_THOAI.md` (cài đặt, cách dùng), chạy cả hai bộ kiểm thử, rà soát độc lập, mở PR.
