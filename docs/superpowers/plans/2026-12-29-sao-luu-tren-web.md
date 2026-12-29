# Sao lưu trên web Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [x]`) syntax.

**Goal:** Trang sao lưu cho quản trị: toàn hệ thống và từng chi nhánh, tải về có nhập lại mật khẩu.
**Architecture:** App `apps/sao_luu`; `dich_vu.py` (thư mục, khóa, luồng nền, zip), `chi_nhanh.py` (xuất một chi nhánh), `views.py`. Trạng thái là tệp trong `SAO_LUU_DIR`, vì ứng dụng chạy nhiều tiến trình.
**Tech Stack:** Django 5.2, openpyxl, zipfile, PowerShell 5.1/bash.
**Spec:** docs/superpowers/specs/2026-12-29-sao-luu-tren-web-design.md

## Global Constraints
- Quyền `he_thong.sao_luu`. Giao diện tiếng Việt. Không thêm thư viện. Chỉ liệt kê thư mục có `SHA256SUMS`.

## Review Focus
- Tên bản sao trong URL dạng `../`: 404.
- Tiến trình chết giữa chừng: khóa quá 90 giây không cập nhật thì bỏ.
- Quản trị một chi nhánh đoán URL bản toàn hệ thống hoặc chi nhánh khác: 403.
- Tệp đính kèm mất trên đĩa: vẫn sao lưu, ghi danh sách tệp thiếu.
- Thêm model mới mà quên khai báo trong bản chi nhánh: kiểm thử báo lỗi.

### Task 1: Toàn hệ thống
**Files:** apps/sao_luu/{apps,urls,views,dich_vu}.py, apps/tai_khoan/migrations/0016_quyen_sao_luu.py, templates/sao_luu/*, config/{settings,urls}.py, templates/_menu.html, scripts/sao_luu.sh, tests/test_sao_luu.py
**Interfaces:** Produces `dich_vu.bat_dau(user, ip, chi_nhanh=None)`, `dich_vu.chay(user_id, ip, chi_nhanh_id=None)`, `dich_vu.ds_ban_sao(user) -> list[BanSao]`, `dich_vu.tim(user, ma) -> BanSao | None`, `dich_vu.nen(thu_muc) -> Iterator[bytes]`.
- [x] Kiểm thử: quyền, phạm vi, mật khẩu, khóa, zip mở được, chạy thật kịch bản sh
- [x] Viết mã, chạy đạt, commit

### Task 2: Từng chi nhánh
**Files:** apps/sao_luu/chi_nhanh.py, tests/test_sao_luu.py
**Interfaces:** Produces `chi_nhanh.xuat(don_vi, thu_muc) -> dict` (số dòng từng bảng, tệp thiếu).
- [x] Kiểm thử: chỉ có dữ liệu chi nhánh đó, không có mật khẩu, mọi model đã khai báo
- [x] Viết mã, chạy đạt, commit

### Task 3: Tài liệu, Windows
**Files:** docs/HUONG_DAN_VAN_HANH.md, apps/tai_khoan/huong_dan.py, .github/workflows/dong-goi-ngoai-tuyen.yml
- [x] Thêm bước CI: gọi `dich_vu.chay` trên máy Windows sạch rồi kiểm tra bản sao; chạy workflow trên nhánh
