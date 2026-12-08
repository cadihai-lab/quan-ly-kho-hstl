"""Cơ cấu tổ chức Agribank CN Khánh Hòa do chi nhánh gửi ngày 08/12/2026.

Chỉ chạy khi CSDL đã có chi nhánh tỉnh mã 4700 (bản cài của chi nhánh); cài mới hoặc CSDL kiểm thử thì bỏ qua.
PGD Nam Nha Trang (PGDNNT) đã giải tán: giữ nguyên tên và 93 hồ sơ, chuyển về dưới Phòng Kế toán và Ngân quỹ (chi nhánh yêu cầu). Không xóa đơn vị nào: đơn vị không còn trong cơ cấu chuyển sang ngừng hoạt động, hồ sơ cũ giữ nguyên liên kết.
"""
from django.db import migrations

CHI_NHANH_TINH = "4700"

# Phòng của chi nhánh tỉnh: (mã, tên, thứ tự). Mã cũ giữ nguyên để không lệch mã hộp, mã hồ sơ đã dùng.
PHONG_TINH = [
    ("BLD", "Ban Lãnh đạo", 0, "KHAC"),
    ("KTNQ", "Phòng Kế toán và Ngân quỹ", 1, "PHONG"),
    ("KHDN", "Phòng Khách hàng Doanh nghiệp", 2, "PHONG"),
    ("KHCN", "Phòng Khách hàng Cá nhân", 3, "PHONG"),
    ("KTGS", "Phòng Kiểm tra, giám sát nội bộ", 4, "PHONG"),
    ("KHQLRR", "Phòng Kế hoạch và Quản lý rủi ro", 5, "PHONG"),
    ("TH", "Phòng Tổng hợp", 6, "PHONG"),
]
# Phòng cũ đã sáp nhập (chi nhánh xác nhận 08/12/2026): Kế hoạch – Nguồn vốn nay là Phòng Kế hoạch và Quản lý rủi ro
# (đổi mã KHNV thành KHQLRR); Quản lý rủi ro nhập vào phòng đó; Điện toán, Dịch vụ và Marketing nhập vào KTNQ.
# Phòng đã nhập: ngừng hoạt động, tên ghi rõ nơi đã nhập vào, đặt dưới phòng mới.
DOI_MA = {"KHNV": "KHQLRR"}
DA_NHAP = [
    ("QLRR", "Phòng Quản lý rủi ro (nay nhập vào Phòng Kế hoạch và Quản lý rủi ro)", "KHQLRR"),
    ("DT", "Phòng Điện toán (nay nhập vào Phòng Kế toán và Ngân quỹ)", "KTNQ"),
    ("DVMK", "Phòng Dịch vụ và Marketing (nay nhập vào Phòng Kế toán và Ngân quỹ)", "KTNQ"),
]

KTNQ, KH, TH = ("KTNQ", "Phòng Kế toán và Ngân quỹ"), ("KH", "Phòng Khách hàng"), ("TH", "Phòng Tổng hợp")

# Chi nhánh loại II theo thứ tự chi nhánh gửi: (mã, mã cũ nếu đã có, tên, các phòng).
CHI_NHANH_LOAI_II = [
    ("4701", "4701", "Chi nhánh Nha Trang Khánh Hòa", [KH, KTNQ]),
    ("CR", None, "Chi nhánh Cam Ranh Khánh Hòa", [KTNQ, KH, TH]),
    ("DK", None, "Chi nhánh Diên Khánh Khánh Hòa", [KH, KTNQ, TH]),
    ("NH", None, "Chi nhánh Ninh Hòa Khánh Hòa", [KH, KTNQ, TH]),
    ("VN", None, "Chi nhánh Vạn Ninh Khánh Hòa", [KTNQ, KH, TH]),
    ("CL", None, "Chi nhánh Cam Lâm Khánh Hòa", [KTNQ, KH]),
    ("BNT", None, "Chi nhánh Bắc Nha Trang Khánh Hòa", [KTNQ, KH]),
    ("NNT", None, "Chi nhánh Nam Nha Trang Khánh Hòa", [KTNQ, KH]),
    ("KS", None, "Chi nhánh Khánh Sơn Khánh Hòa", [KTNQ, KH]),
    ("KV", None, "Chi nhánh Khánh Vĩnh Khánh Hòa", [KTNQ, KH]),
]


def ap_dung(apps, schema_editor):
    DonVi = apps.get_model("to_chuc", "DonVi")
    tinh = DonVi.objects.filter(ma=CHI_NHANH_TINH).first()
    if tinh is None:
        return

    def dat(ma, ten, loai, cha, thu_tu, ma_cu=None):
        dv = DonVi.objects.filter(ma=ma_cu or ma).first() or DonVi.objects.filter(ma=ma).first()
        if dv is None:
            dv = DonVi(ma=ma)
        dv.ma, dv.ten, dv.loai, dv.don_vi_cha, dv.thu_tu, dv.con_hieu_luc = ma, ten, loai, cha, thu_tu, True
        dv.save()
        return dv

    for ma_cu, ma_moi in DOI_MA.items():
        if not DonVi.objects.filter(ma=ma_moi).exists():
            DonVi.objects.filter(ma=ma_cu).update(ma=ma_moi)
    for ma, ten, thu_tu, loai in PHONG_TINH:
        dat(ma, ten, loai, tinh, thu_tu)
    for ma, ten, ma_moi in DA_NHAP:
        DonVi.objects.filter(ma=ma).update(ten=ten, con_hieu_luc=False, don_vi_cha=DonVi.objects.get(ma=ma_moi))
    DonVi.objects.filter(ma="PGDNNT").update(don_vi_cha=DonVi.objects.get(ma="KTNQ"))

    for i, (ma, ma_cu, ten, phong) in enumerate(CHI_NHANH_LOAI_II):
        cn = dat(ma, ten, "CHI_NHANH", tinh, 10 + i, ma_cu)
        for j, (ma_p, ten_p) in enumerate(phong):
            dat(f"{ma}-{ma_p}", ten_p, "PHONG", cn, j + 1)


class Migration(migrations.Migration):
    dependencies = [("to_chuc", "0001_initial")]
    operations = [migrations.RunPython(ap_dung, migrations.RunPython.noop)]
