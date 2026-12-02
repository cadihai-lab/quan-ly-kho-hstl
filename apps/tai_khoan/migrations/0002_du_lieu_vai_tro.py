"""Danh sách quyền giai đoạn 1 và 10 vai trò theo tài liệu phân tích.

Vai trò và việc gán quyền là cấu hình: sửa được trên màn hình Vai trò.
Các giai đoạn sau sẽ thêm quyền mới bằng migration riêng.
"""
from django.db import migrations

QUYEN = [
    ("he_thong.quan_ly_don_vi", "Quản lý danh mục đơn vị", "Hệ thống"),
    ("he_thong.quan_ly_nguoi_dung", "Quản lý tài khoản người dùng", "Hệ thống"),
    ("he_thong.quan_ly_vai_tro", "Quản lý vai trò và phân công", "Hệ thống"),
    ("he_thong.xem_nhat_ky", "Xem và kiểm tra nhật ký hệ thống", "Hệ thống"),
]

# (mã, tên, căn cứ, mô tả, quyền giai đoạn 1)
VAI_TRO = [
    ("CAN_BO_LAP_HO_SO", "Cán bộ lập hồ sơ", "QT 2719 Đ5, Đ6", "Mở, cập nhật, kết thúc hồ sơ; lập mục lục nộp lưu.", []),
    ("LANH_DAO_DON_VI", "Lãnh đạo đơn vị, bộ phận", "QT 2719 Đ5", "Kiểm tra, ký mục lục văn bản, duyệt giao nộp.", []),
    ("CAN_BO_LUU_TRU", "Cán bộ lưu trữ hiện hành", "QT 2719 Đ6, Đ11, Đ13", "Tiếp nhận nộp lưu, bàn giao nhập kho, lập danh mục hủy.", []),
    ("QUAN_LY_KHO", "Người quản lý kho", "QT 2719 Đ8–Đ12", "Nhập kho, xếp giá, giao trả tài liệu, sổ ra vào kho, sổ chìa khóa.", []),
    ("LANH_DAO_LUU_TRU", "Lãnh đạo đơn vị lưu trữ hiện hành", "QT 2719 Đ10, Đ12", "Duyệt phiếu khai thác, ra vào kho, xử lý hư hỏng mất mát.", ["he_thong.xem_nhat_ky"]),
    ("NGUOI_CO_THAM_QUYEN", "Người có thẩm quyền", "QĐ 424 Đ2.22; QT 2719 Đ3.13", "Giám đốc chi nhánh hoặc người được ủy quyền.", []),
    ("NGUOI_SU_DUNG", "Người sử dụng tài liệu", "QT 2719 Đ12; QĐ 424 Đ14", "Đăng ký khai thác, nhận và trả tài liệu.", []),
    ("HOI_DONG_XET_HUY", "Thành viên Hội đồng xét hủy", "QĐ 424 Đ17", "Xem danh mục đề nghị hủy, cho ý kiến, ký biên bản.", []),
    ("QUAN_TRI_HE_THONG", "Quản trị hệ thống", "Suy luận", "Quản lý tài khoản, vai trò, đơn vị. Không có quyền nghiệp vụ trên hồ sơ.",
     ["he_thong.quan_ly_don_vi", "he_thong.quan_ly_nguoi_dung", "he_thong.quan_ly_vai_tro"]),
    ("KIEM_TRA_KIEM_SOAT", "Kiểm tra, kiểm soát (chỉ xem)", "Suy luận", "Xem hồ sơ, báo cáo, nhật ký phục vụ kiểm tra chuyên đề.", ["he_thong.xem_nhat_ky"]),
]


def tao(apps, schema_editor):
    Quyen = apps.get_model("tai_khoan", "Quyen")
    VaiTro = apps.get_model("tai_khoan", "VaiTro")
    for ma, ten, nhom in QUYEN:
        Quyen.objects.update_or_create(ma=ma, defaults={"ten": ten, "nhom": nhom})
    for ma, ten, nguon, mo_ta, ds_quyen in VAI_TRO:
        vt, _ = VaiTro.objects.update_or_create(ma=ma, defaults={"ten": ten, "nguon": nguon, "mo_ta": mo_ta})
        vt.quyen.set(Quyen.objects.filter(ma__in=ds_quyen))


class Migration(migrations.Migration):
    dependencies = [("tai_khoan", "0001_initial")]
    operations = [migrations.RunPython(tao, migrations.RunPython.noop)]
