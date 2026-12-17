"""Tệp Excel mẫu cho các chỗ nhập bằng Excel (người dùng 17/12/2026: chỗ nào nhập được bằng Excel thì phải có tệp
mẫu để tải về, điền rồi nhập vào).

Mọi tệp mẫu cùng một khuôn: trang dữ liệu (dòng tiêu đề cột tô màu, các dòng ví dụ bằng dữ liệu hư cấu, ghi rõ
"(Ví dụ, xóa dòng này)") và trang "Huong dan" giải thích từng cột. Dòng ví dụ chưa xóa thì bị báo lỗi, không nhập.
"""
import io

from django.http import HttpResponse

DAU_VI_DU = "(Ví dụ, xóa dòng này)"
LOAI_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def la_dong_vi_du(gia_tri):
    return str(gia_tri or "").strip().lower().startswith("(ví dụ")


def tao_tep(*, ten_trang, tieu_de, vi_du, huong_dan, do_rong=None, cot_chu=(), ghi_chu_cuoi="", cot_ngay=(),
            trang_them=(), o_chon=None):
    """-> bytes của tệp .xlsx.

    tieu_de: tên cột; vi_du: các dòng ví dụ; huong_dan: [(cột, bắt buộc, cách ghi)];
    cot_chu: chỉ số cột (0..) định dạng Văn bản để giữ số 0 đầu (CIF, số tài khoản, ngày ghi dạng chữ).
    cot_ngay: chỉ số cột định dạng ngày dd/mm/yyyy.
    trang_them: [(tên trang, tiêu đề, các dòng, độ rộng)] trang tra cứu thêm (danh mục, đơn vị…).
    o_chon: {chỉ số cột: (tên trang thêm, số dòng)}: ô của cột đó có danh sách chọn lấy từ cột A của trang thêm
    (vẫn cho gõ giá trị khác; hệ thống kiểm tra khi tải lên).
    """
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = ten_trang
    ws.append(list(tieu_de))
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="F7E8EC")
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for d in vi_du:
        ws.append(list(d))
    ws.freeze_panes = "A2"
    for j in cot_chu:
        chu_cot = get_column_letter(j + 1)
        for i in range(2, 1001):  # định dạng sẵn 1.000 dòng đầu là Văn bản
            ws[f"{chu_cot}{i}"].number_format = "@"
    for j in cot_ngay:
        chu_cot = get_column_letter(j + 1)
        for i in range(2, 1001):
            ws[f"{chu_cot}{i}"].number_format = "dd/mm/yyyy"
    for j, w in enumerate(do_rong or [18] * len(tieu_de)):
        ws.column_dimensions[get_column_letter(j + 1)].width = w
    for ten, td, dong, rong in trang_them:
        t = wb.create_sheet(ten)
        t.append(list(td))
        for c in t[1]:
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor="F7E8EC")
        for d in dong:
            t.append(list(d))
        for j, w in enumerate(rong):
            t.column_dimensions[get_column_letter(j + 1)].width = w
        for i in range(2, len(dong) + 2):
            t[f"A{i}"].number_format = "@"
        t.freeze_panes = "A2"
    if o_chon:
        from openpyxl.worksheet.datavalidation import DataValidation

        for j, (ten, so) in o_chon.items():
            if not so:
                continue
            dv = DataValidation(type="list", formula1=f"'{ten}'!$A$2:$A${so + 1}", allow_blank=True,
                                showErrorMessage=True, errorStyle="warning",
                                errorTitle="Giá trị không có trong danh sách",
                                error="Giá trị này không có trong danh sách chọn. Vẫn giữ?")
            chu_cot = get_column_letter(j + 1)
            dv.add(f"{chu_cot}2:{chu_cot}1000")
            ws.add_data_validation(dv)

    hd = wb.create_sheet("Huong dan")
    if trang_them:
        wb.move_sheet(hd, offset=-len(trang_them))
    hd.append(["Cột", "Bắt buộc", "Cách ghi"])
    for d in huong_dan:
        hd.append(list(d))
    hd.append([])
    for dong in [
        "Dòng tiêu đề cột giữ nguyên, không đổi tên cột. Mỗi dòng bên dưới là một dòng dữ liệu.",
        f"Các dòng ghi '{DAU_VI_DU}' là VÍ DỤ HƯ CẤU: xóa trước khi nhập, nếu không hệ thống báo lỗi.",
        "Ngày ghi dd/mm/yyyy (ví dụ 05/03/2024). Số có số 0 ở đầu (CIF, số tài khoản) để ô dạng Văn bản (Text).",
        "Lưu tệp dạng Excel (.xlsx). Hệ thống kiểm tra hết tệp và cho xem trước; có lỗi thì chưa ghi gì.",
        "Một tệp chỉ nhập được một lần (tệp trùng nội dung bị chặn) để tránh ghi trùng.",
    ] + ([ghi_chu_cuoi] if ghi_chu_cuoi else []):
        hd.append(["", "", dong])
    for c in hd[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="F7E8EC")
    for dong in hd.iter_rows(min_row=2):
        dong[2].alignment = Alignment(wrap_text=True, vertical="top")
    hd.column_dimensions["A"].width, hd.column_dimensions["B"].width, hd.column_dimensions["C"].width = 30, 10, 95
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def tra_ve(noi_dung, ten_tep):
    r = HttpResponse(noi_dung, content_type=LOAI_XLSX)
    r["Content-Disposition"] = f'attachment; filename="{ten_tep}"'
    return r
