# Sửa đổi, bổ sung danh mục Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans.

**Goal:** Quản trị lập bản sửa đổi danh mục bằng tay, chỉ gõ các dòng thay đổi.
**Architecture:** Nghiệp vụ mới ở `apps/danh_muc/sua_doi.py`; view, form, mẫu trang theo nếp sẵn có. Thêm một cột `nguoi_da_sua`.
**Tech Stack:** Django 5.2, PostgreSQL.
**Spec:** docs/superpowers/specs/2026-12-30-sua-doi-danh-muc-design.md

## Global Constraints
- Danh mục đã ban hành không đổi được; giữ trigger. Người nhập không tự ghi nhận ban hành, trừ Quản trị hệ thống (quyết định 30/12/2026).
- Migration đặt ở `danh_muc/0003` (PR #101 đã dùng `tai_khoan/0016`).

## Review Focus
- Số ký hiệu trùng khi thêm hoặc sửa: báo lỗi ở ô, không lỗi 500.
- STT chèn giữa: không vi phạm ràng buộc duy nhất.
- Gõ "10" thay vì "10 năm": bị chặn, không lặng lẽ thành "khác".
- Thêm, bỏ dòng ở danh mục đã ban hành bằng địa chỉ trực tiếp: bị từ chối.
- Hai bản sửa đổi cùng gốc: bản thứ hai không ghi nhận được.

### Task 1: Nghiệp vụ (`apps/danh_muc/sua_doi.py`, `tests/test_sua_doi_danh_muc.py`)
**Produces:** `lap_ban_sua_doi(goc, bang, nguoi_dung) -> BangDanhMuc`, `luu_dong(loai, nguoi_dung, ten_nhom_moi="") -> LoaiHoSo`,
`bo_dong(loai, nguoi_dung)`, `so_sanh(bang) -> {"them": [...], "sua": [(moi, [(nhan, cu, moi)])], "bo": [...]} | None`
- [ ] Kiểm thử hỏng trước, viết mã, chạy lại đạt, commit.

### Task 2: Trang và quyền (`views.py`, `forms.py`, `urls.py`, templates, `migrations/0003`)
Địa chỉ: `danh_muc_sua_doi` (<pk>/sua-doi/), `danh_muc_loai_them` (<pk>/them-dong/), `danh_muc_loai_bo` (dong/<pk>/bo/, POST).
- [ ] Kiểm thử qua client với QUAN_TRI_HE_THONG, viết mã, đạt, commit.

### Task 3: Hồ sơ đang lập chọn sẵn mục cùng số ký hiệu (`apps/ho_so/forms.py`)
- [ ] Kiểm thử, viết mã, đạt; cập nhật hướng dẫn; chạy toàn bộ; commit.
