"""Hướng dẫn sử dụng theo vai trò (nút "Hướng dẫn" trên thanh trên, người dùng yêu cầu 06/12/2026).

Mỗi vai trò có một chuỗi bước. Mỗi bước chỉ vào đúng nút, cột hoặc ô trên trang thật (làm nổi bật trên nền trang) và
nói cách nhập. Nội dung chỉ mô tả các bước mà hệ thống đã làm; không thêm quy định mới. Nơi có căn cứ trong QT 2719
thì ghi đúng điều đã dùng trong mã nguồn; chỗ nào là cách làm của hệ thống thì không dẫn văn bản.

Mỗi bước:
- tieu_de, noi: tiêu đề và câu giải thích ngắn.
- nhap: danh sách "cách nhập" (không bắt buộc).
- trang: tên URL của trang mở bước này (trang danh sách, không cần mã hồ sơ).
- khop: biểu thức chính quy của đường dẫn nơi hiện chú thích; bỏ trống thì là đường dẫn của "trang".
- chon, chu: bộ chọn CSS của phần cần làm nổi bật và (nếu có) chữ nằm trong phần đó, để chọn đúng nút.
- khi: một câu cho biết khi nào phần đó mới hiện (nút hiện theo quyền hoặc trạng thái).
- trang_chon, trang_chu, trang_noi: khi người dùng đang ở trang danh sách ("trang") mà bước nằm ở trang chi tiết ("khop"), chỉ vào phần
  trang_chon trên danh sách (ví dụ dòng đầu tiên) kèm câu trang_noi cho biết bấm vào đâu.
"""
from django.urls import reverse

def _o(trang, khop, truong, tieu_de, noi, nhap=None, khi=None):
    """Bước chỉ vào một ô của form (làm nổi cả khung gồm nhãn, ô nhập và chú thích)."""
    b = {"tieu_de": tieu_de, "trang": trang, "chon": f".mb-3:has(#id_{truong})", "noi": noi}
    if khop:
        b["khop"] = khop
    if nhap:
        b["nhap"] = nhap
    if khi:
        b["khi"] = khi
    return b


def _nut(trang, khop, tieu_de, noi, chu, chon="form button[type=submit]", khi=None):
    b = {"tieu_de": tieu_de, "trang": trang, "chon": chon, "chu": chu, "noi": noi}
    if khop:
        b["khop"] = khop
    if khi:
        b["khi"] = khi
    return b


_KET_THUC = r"^/ho-so/\d+/ket-thuc/$"
_LAP = r"^/ho-so/\d+/lap/$"
_DOT = r"^/ho-so/nop-luu/\d+/$"
_CHON_DOT = "table tbody a"
_HANG_DOT = "table tbody tr"  # dòng của bảng đợt; lọc theo chữ trạng thái (trang_chu)

# Mã vai trò (tai_khoan.VaiTro.ma) ứng với từng bộ hướng dẫn, để đánh dấu "vai trò của bạn".
HUONG_DAN = [
    {
        "ma": "lap_ho_so",
        "ten": "Lập hồ sơ ở phòng (cán bộ lập hồ sơ)",
        "mo_ta": "Mở hồ sơ, nhập văn bản, kết thúc, nộp lưu.",
        "vai_tro": ["CAN_BO_LAP_HO_SO", "LANH_DAO_DON_VI"],
        "buoc": [
            {"tieu_de": "Mở hồ sơ ngay khi bắt đầu công việc", "trang": "ho_so_dang_lap", "chon": "a.btn", "chu": "Mở hồ sơ mới",
             "noi": "Hồ sơ được mở trên hệ thống từ đầu công việc (QT 2719 Điều 5). Bấm \"Mở hồ sơ mới\".",
             "nhap": ["Tiêu đề: nội dung công việc của hồ sơ.",
                      "Loại hồ sơ theo danh mục: chọn đúng mục, thời hạn bảo quản tự lấy theo mục đó, bạn không ghi tay.",
                      "Không ghi ký hiệu thông tin (mã hồ sơ): cán bộ lưu trữ ghi khi tiếp nhận."]},
            {"tieu_de": "Ô 1: Đơn vị hình thành hồ sơ", "trang": "ho_so_mo", "chon": ".mb-3:has(#id_don_vi)",
             "noi": "Chọn phòng hình thành hồ sơ. Hệ thống đã chọn sẵn phòng của tài khoản bạn; đúng rồi thì không cần đổi.",
             "nhap": ["Chỉ chọn được đơn vị nằm trong phạm vi quyền của bạn."]},
            {"tieu_de": "Ô 2: Loại hồ sơ theo danh mục", "trang": "ho_so_mo", "chon": ".mb-3:has(#id_loai_ho_so)",
             "noi": "Bấm vào ô rồi gõ vài chữ để tìm mục. Chọn đúng mục của hồ sơ này.",
             "nhap": ["Thời hạn bảo quản tự lấy theo mục đã chọn, bạn không ghi tay.",
                      "Không thấy mục cần dùng thì báo lưu trữ, không chọn tạm mục khác."]},
            {"tieu_de": "Ô 3: Tiêu đề hồ sơ", "trang": "ho_so_mo", "chon": ".mb-3:has(#id_tieu_de)",
             "noi": "Gõ nội dung công việc của hồ sơ vào ô này.",
             "nhap": ["Không ghi ký hiệu thông tin (mã hồ sơ): cán bộ lưu trữ ghi khi tiếp nhận."]},
            {"tieu_de": "Ô 4: Ngày mở hồ sơ", "trang": "ho_so_mo", "chon": ".mb-3:has(#id_ngay_mo)",
             "noi": "Hệ thống điền sẵn ngày hôm nay. Hồ sơ mở ngày khác thì bấm vào ô và chọn ngày đó."},
            {"tieu_de": "Ô 5: Hình thức hồ sơ", "trang": "ho_so_mo", "chon": ".mb-3:has(#id_hinh_thuc)",
             "noi": "Chọn hình thức của hồ sơ trong danh sách.",
             "khi": "Ô Ghi chú bên dưới không bắt buộc, có thể bỏ trống."},
            {"tieu_de": "Bấm Lưu để mở hồ sơ", "trang": "ho_so_mo", "chon": "form button[type=submit]", "chu": "Lưu",
             "noi": "Kiểm tra lại các ô có dấu * rồi bấm \"Lưu\". Hệ thống mở hồ sơ và chuyển sang trang nhập văn bản. "
                    "Nếu có ô báo đỏ thì sửa ô đó rồi bấm Lưu lại. Muốn bỏ thì bấm \"Hủy\"."},
            {"tieu_de": "Nhập dần văn bản vào mục lục (M02)", "trang": "ho_so_dang_lap", "khop": _LAP,
             "chon": "summary", "chu": "Thêm văn bản",
             "trang_chon": _CHON_DOT, "trang_noi": "Bấm tên hồ sơ cần nhập văn bản để vào trang lập hồ sơ.",
             "noi": "Mở hồ sơ đang lập, bấm \"Thêm văn bản\" mỗi khi có văn bản mới. Form nhập sẽ mở ra ngay bên dưới."},
            {"tieu_de": "Điền thông tin văn bản", "trang": "ho_so_dang_lap", "khop": _LAP, "chon": "details[open] form",
             "khi": "Bấm \"Thêm văn bản\" ở bước trước để mở form.",
             "noi": "Mỗi văn bản là một dòng của mục lục M02. Điền các ô trong khung được tô sáng.",
             "nhap": ["Số TT: số thứ tự văn bản trong hồ sơ, hệ thống điền sẵn số tiếp theo, không được trùng.",
                      "Tên loại và trích yếu nội dung văn bản: bắt buộc.",
                      "Số và ký hiệu văn bản, ngày tháng năm, tác giả, tờ số (hoặc trang số), ghi chú: ghi theo văn bản."]},
            _nut("ho_so_dang_lap", _LAP, "Bấm Thêm để lưu dòng văn bản",
                 "Bấm \"Thêm\". Văn bản hiện trong bảng mục lục. Ghi nhầm thì bấm \"Bỏ dòng\" ở cuối dòng đó. "
                 "Có văn bản mới thì lại bấm \"Thêm văn bản\".", "Thêm", chon="details[open] form button[type=submit]",
                 khi="Hiện sau khi đã mở form Thêm văn bản."),
            {"tieu_de": "Kết thúc hồ sơ", "trang": "ho_so_dang_lap", "khop": _LAP, "chon": "a.btn", "chu": "Kết thúc hồ sơ",
             "trang_chon": _CHON_DOT, "trang_noi": "Bấm tên hồ sơ đã làm xong công việc.",
             "noi": "Khi công việc xong, bấm \"Kết thúc hồ sơ\" để lập chứng từ kết thúc (M03) và in bìa M01. Trang tiếp theo là form kết thúc.",
             "nhap": ["Hồ sơ dày quá 5 cm thì tách tập (QT 2719 Điều 5)."]},
            _o("ho_so_dang_lap", _KET_THUC, "thoi_gian_bat_dau", "Ô: Thời gian bắt đầu",
               "Ngày sớm nhất của tài liệu trong hồ sơ. Hệ thống điền sẵn theo văn bản đã nhập nếu có.",
               ["Ghi 15/03/2024, 03/2024 hoặc 2024."]),
            _o("ho_so_dang_lap", _KET_THUC, "thoi_gian_ket_thuc", "Ô: Thời gian kết thúc",
               "Ngày muộn nhất của tài liệu trong hồ sơ, ghi cùng kiểu với ô trên."),
            _o("ho_so_dang_lap", _KET_THUC, "so_to_trang", "Ô: Số tờ của hồ sơ",
               "Số tờ (hoặc số trang) của cả hồ sơ. Phải là số từ 1 trở lên."),
            _o("ho_so_dang_lap", _KET_THUC, "ghi_muc_luc", "Ô: Ghi mục lục văn bản (M02)",
               "Tích ô này nếu hồ sơ ghi mục lục văn bản; không tích thì in chứng từ kết thúc (M03).",
               ["QT 2719 Điều 5: mục lục văn bản ghi với hồ sơ vĩnh viễn; hồ sơ có thời hạn khi được người có thẩm quyền phê duyệt."]),
            _o("ho_so_dang_lap", _KET_THUC, "tu_so", "Ô: Được đánh từ số, đến số",
               "Số thứ tự tờ đầu và tờ cuối của hồ sơ. Hệ thống điền sẵn theo số tờ, sửa nếu khác.",
               ["Có số trùng (ví dụ 15a, 15b) hoặc số khuyết thì ghi ở hai ô ngay bên dưới, không có thì để trống."]),
            _o("ho_so_dang_lap", _KET_THUC, "ngay_lap", "Ô: Ngày lập chứng từ kết thúc",
               "Hệ thống điền sẵn ngày hôm nay. Lập ngày khác thì chọn ngày đó."),
            _nut("ho_so_dang_lap", _KET_THUC, "Bấm Lưu để kết thúc hồ sơ",
                 "Bấm \"Lưu\". Hệ thống quay về trang lập hồ sơ, từ đó bạn in bìa M01 và mục lục M02 hoặc chứng từ M03, "
                 "rồi bấm \"Nộp lưu\". Ô báo đỏ thì sửa ô đó rồi Lưu lại.", "Lưu"),
            {"tieu_de": "Nộp lưu", "trang": "ho_so_dang_lap", "khop": r"^/ho-so/\d+/lap/$", "chon": "button", "chu": "Nộp lưu",
             "khi": "Nút hiện sau khi đã kết thúc hồ sơ.",
             "noi": "Bấm \"Nộp lưu\" để đưa hồ sơ vào đợt nộp lưu của đơn vị (hệ thống tự tạo đợt nếu chưa có). "
                    "Muốn chỉ in, không lưu lên hệ thống thì chọn \"Chỉ in\" ở đầu trang."},
            {"tieu_de": "Gửi lưu trữ", "trang": "dot_nop_luu_ds", "khop": _DOT, "chon": "button", "chu": "Gửi lưu trữ",
             "trang_chon": _HANG_DOT, "trang_chu": "Đơn vị đang lập", "trang_noi": "Bấm số đợt của phòng bạn (đợt \"Đơn vị đang lập\").",
             "khi": "Cần tài khoản có quyền lập hồ sơ nộp lưu.",
             "noi": "Mở đợt nộp lưu, kiểm tra danh sách rồi bấm \"Gửi lưu trữ\". In Mục lục M04 và Biên bản M05, ký, tải bản quét lên.",
             "nhap": ["Lưu trữ không nhận hồ sơ chưa đầy đủ, chưa biên mục (QT 2719 Điều 6)."]},
            {"tieu_de": "Nhập sai thì sửa hoặc hủy", "trang": "dot_nop_luu_ds", "khop": r"^/ho-so/nop-luu/\d+/$",
             "chon": "table", "chu": None,
             "noi": "Chưa gửi: bấm \"Hủy dòng\" (hoặc \"Trả lại người lập\" nếu hồ sơ phòng đã lập). Chỉ sai tên thì mở hồ sơ, bấm \"Sửa\". "
                    "Đã gửi lưu trữ: lưu trữ hủy từng dòng hoặc trả cả đợt lại cho bạn kèm lý do."},
        ],
    },
    {
        "ma": "luu_tru_nhap",
        "ten": "Cán bộ lưu trữ: tiếp nhận và nhập",
        "mo_ta": "Nhận đợt nộp lưu, ghi phông, ký hiệu, số rồi chuyển kiểm soát.",
        "vai_tro": ["CAN_BO_LUU_TRU"],
        "buoc": [
            {"tieu_de": "Tìm đợt đang chờ nhập", "trang": "dot_nop_luu_ds", "menu": "dot_nop_luu_ds",
             "noi": "Vào \"Nộp lưu\". Lọc trạng thái \"Chờ lưu trữ tiếp nhận\" hoặc xem ở Việc cần làm trên Tổng quan."},
            {"tieu_de": "Mở đợt và bấm Nhập", "trang": "dot_nop_luu_ds", "khop": _DOT, "chon": "a.btn", "chu": "Nhập: ghi ký hiệu",
             "trang_chon": _HANG_DOT, "trang_chu": "Chờ lưu trữ tiếp nhận", "trang_noi": "Bấm số của đợt có trạng thái \"Chờ lưu trữ tiếp nhận\".",
             "khi": "Nút hiện khi đợt đang ở \"Chờ lưu trữ tiếp nhận\" và bạn có quyền tiếp nhận.",
             "noi": "Kiểm tra hồ sơ có đầy đủ, đã biên mục. Chưa đạt thì bấm \"Trả lại đơn vị\" và ghi lý do."},
            {"tieu_de": "Chọn phông", "trang": "dot_nop_luu_ds", "khop": r"^/ho-so/nop-luu/\d+/tiep-nhan/$", "chon": "select[name=phong], .card",
             "noi": "Mỗi đơn vị (chi nhánh) là một phông.",
             "nhap": ["Chưa có phông thì bấm \"Tạo phông\" ngay tại trang này: ghi số phông, tên, đơn vị. Lần sau tự chọn.",
                      "Số phông do lưu trữ quy định."]},
            {"tieu_de": "Ghi ký hiệu thông tin cho từng hồ sơ", "trang": "dot_nop_luu_ds", "khop": r"^/ho-so/nop-luu/\d+/tiep-nhan/$",
             "chon": "input[name^=ma_]", "chu": None,
             "noi": "Ký hiệu là mã của hồ sơ (M01, ghi chú 2). Mở mục \"Cách ghi ký hiệu thông tin\" ngay trên trang để xem gợi ý và các ký hiệu đơn vị đã dùng gần đây.",
             "nhap": ["Không trùng trong cùng đơn vị; mỗi tập có ký hiệu riêng.", "Ngắn, không dấu, không khoảng trắng vì sẽ in trên nhãn QR.",
                      "Hệ thống không tự đặt ký hiệu."]},
            {"tieu_de": "Số quản lý và hồ sơ số", "trang": "dot_nop_luu_ds", "khop": r"^/ho-so/nop-luu/\d+/tiep-nhan/$",
             "chon": "input[name^=sql_]", "chu": None,
             "noi": "Hệ thống gợi ý số tiếp theo trong phông. Sửa được, hệ thống chặn số đã dùng."},
            {"tieu_de": "Xác nhận nhập, chuyển kiểm soát", "trang": "dot_nop_luu_ds", "khop": r"^/ho-so/nop-luu/\d+/tiep-nhan/$",
             "chon": "button", "chu": "Xác nhận nhập",
             "noi": "Đợt chuyển cho một cán bộ lưu trữ khác kiểm soát. Nhập sai thì ở trang đợt bấm \"Hủy\" ở dòng đó hoặc nhờ người kiểm soát trả lại."},
            {"tieu_de": "Sau khi lãnh đạo phê duyệt: lập đợt nhập kho", "trang": "dot_nop_luu_ds", "khop": _DOT,
             "chon": "a.btn", "chu": "Lập đợt nhập kho cho",
             "trang_chon": _HANG_DOT, "trang_chu": "chờ nhập kho", "trang_noi": "Bấm số của đợt có trạng thái \"Đã phê duyệt, chờ nhập kho\".",
             "khi": "Nút hiện khi đợt đã phê duyệt, còn hồ sơ chưa nhập kho và bạn có quyền tiếp nhận.",
             "noi": "Bấm \"Lập đợt nhập kho cho … hồ sơ này\". Trang tiếp theo là form lập đợt bàn giao nhập kho."},
            _o("nhap_kho_ds", r"^/ho-so/nhap-kho/them/$", "nguoi_nhan", "Ô: Người quản lý kho nhận",
               "Chọn người nhận hồ sơ vào kho. Danh sách chỉ có người có quyền nhập kho.",
               ["Cán bộ lưu trữ kiêm người quản lý kho thì chọn chính mình; khi đó không cần mẫu M06 (QT 2719)."]),
            _o("nhap_kho_ds", r"^/ho-so/nhap-kho/them/$", "tinh_trang", "Ô: Tình trạng hồ sơ, tài liệu",
               "Ghi tình trạng tài liệu lúc bàn giao nếu có điều cần ghi. Ô này có thể để trống."),
            _nut("nhap_kho_ds", r"^/ho-so/nhap-kho/them/$", "Bấm Lưu để lập đợt",
                 "Bấm \"Lưu\". Hệ thống mở đợt bàn giao nhập kho, đã có sẵn các hồ sơ của đợt nộp lưu. Người quản lý kho "
                 "mở đợt đó để xếp hộp và xác nhận nhập kho.", "Lưu"),
        ],
    },
    {
        "ma": "kiem_soat",
        "ten": "Cán bộ lưu trữ: kiểm soát",
        "mo_ta": "Đối chiếu đợt đã nhập; đạt thì chuyển lãnh đạo, chưa đạt thì trả lại.",
        "vai_tro": ["CAN_BO_LUU_TRU"],
        "buoc": [
            {"tieu_de": "Tìm đợt chờ kiểm soát", "trang": "dot_nop_luu_ds", "menu": "dot_nop_luu_ds",
             "noi": "Lọc \"Lưu trữ đã nhập, chờ kiểm soát\" hoặc mở từ Việc cần làm. Bạn phải là người khác người đã nhập, đã lập hoặc đã gửi đợt này."},
            {"tieu_de": "Đối chiếu ký hiệu, phông, số", "trang": "dot_nop_luu_ds", "khop": _DOT, "chon": "table", "chu": None,
             "trang_chon": _HANG_DOT, "trang_chu": "chờ kiểm soát", "trang_noi": "Bấm số của đợt có trạng thái \"Lưu trữ đã nhập, chờ kiểm soát\".",
             "noi": "Xem từng dòng với hồ sơ thực tế. Hồ sơ nào không nhận thì bấm \"Hủy\" ở dòng đó và ghi lý do."},
            {"tieu_de": "Đạt hoặc trả lại", "trang": "dot_nop_luu_ds", "khop": r"^/ho-so/nop-luu/\d+/$", "chon": "form", "chu": "Kiểm soát đạt",
             "khi": "Khung hiện khi đợt đang chờ kiểm soát và bạn có quyền kiểm soát.",
             "noi": "Đạt: bấm \"Kiểm soát đạt, chuyển phê duyệt\". Chưa đạt: ghi lý do rồi bấm \"Trả lại cán bộ nhập\". Lý do là bắt buộc."},
        ],
    },
    {
        "ma": "lanh_dao",
        "ten": "Lãnh đạo lưu trữ: phê duyệt",
        "mo_ta": "Phê duyệt đợt nộp lưu, đề xuất xóa hồ sơ, phiếu khai thác.",
        "vai_tro": ["LANH_DAO_LUU_TRU"],
        "buoc": [
            {"tieu_de": "Phê duyệt đợt nộp lưu", "trang": "dot_nop_luu_ds", "khop": _DOT, "chon": "form", "chu": "Phê duyệt",
             "trang_chon": _HANG_DOT, "trang_chu": "chờ lãnh đạo phê duyệt", "trang_noi": "Bấm số của đợt có trạng thái \"Đã kiểm soát, chờ lãnh đạo phê duyệt\".",
             "khi": "Khung hiện khi đợt đã qua kiểm soát. Bạn không duyệt đợt do chính mình nhập, lập hoặc gửi.",
             "noi": "Phê duyệt xong thì hồ sơ \"đã phê duyệt nộp lưu\" và được nhập kho. Chưa duyệt: ghi lý do và trả lại kiểm soát."},
            {"tieu_de": "Duyệt đề xuất xóa hồ sơ", "trang": "de_xuat_xoa_ds", "chon": "table", "chu": None,
             "noi": "Hồ sơ đã duyệt hoặc đã vào kho chỉ xóa khi cán bộ lưu trữ đề xuất kèm lý do và bạn duyệt. Xóa thì hồ sơ biến khỏi danh sách, dữ liệu và nhật ký vẫn giữ.",
             "nhap": ["\"Duyệt xóa\" hoặc \"Không duyệt\" (bắt buộc ghi lý do khi không duyệt)."]},
            {"tieu_de": "Duyệt phiếu yêu cầu khai thác", "trang": "phieu_ds", "menu": "phieu_ds",
             "noi": "Phiếu đã được người quản lý kho kiểm tra sẽ chờ bạn duyệt. Mở phiếu, duyệt hoặc ghi lý do không duyệt."},
            {"tieu_de": "Duyệt ra vào kho (M09)", "trang": "so_ra_vao", "menu": "so_ra_vao",
             "noi": "Người quản lý kho ghi lượt ra vào kho, bạn duyệt hoặc từ chối kèm lý do."},
        ],
    },
    {
        "ma": "quan_ly_kho",
        "ten": "Người quản lý kho",
        "mo_ta": "Nhận hồ sơ nhập kho, xếp hộp, xếp giá, giao trả tài liệu.",
        "vai_tro": ["QUAN_LY_KHO"],
        "buoc": [
            {"tieu_de": "Tạo hộp, cặp, bìa", "trang": "hop_ds", "menu": "hop_ds",
             "noi": "Tạo hộp hoặc cặp trước, đặt vào tầng kệ. Số hộp tự do nhưng không trùng. Bấm \"Thêm hộp\" ở bước sau."},
            {"tieu_de": "Bấm Thêm hộp", "trang": "hop_ds", "chon": "a.btn", "chu": "Thêm hộp",
             "khi": "Nút hiện khi bạn có quyền quản lý hộp.",
             "noi": "Bấm \"Thêm hộp\" để mở form tạo hộp, cặp hoặc bìa mới."},
            _o("hop_them", None, "loai", "Ô: Loại dụng cụ",
               "Chọn hộp, cặp hoặc bìa. Dùng cặp thì nhãn ghi CẶP SỐ, bìa thì BÌA SỐ (QT 2719 mẫu M08)."),
            _o("hop_them", None, "ma", "Ô: Số hộp/cặp/bìa",
               "Gõ số hộp, cặp hoặc bìa. Số do bạn đặt, không được trùng với hộp khác."),
            _o("hop_them", None, "vi_tri", "Ô: Vị trí",
               "Chọn tầng kệ nơi đặt hộp. Bấm vào ô rồi gõ vài chữ để tìm. Sau này đổi vị trí phải dùng chức năng Di chuyển."),
            _o("hop_them", None, "don_vi", "Ô: Đơn vị có tài liệu",
               "Chọn đơn vị có tài liệu trong hộp. Tên đơn vị này in trên nhãn M08."),
            _nut("hop_them", None, "Bấm Lưu để tạo hộp",
                 "Bấm \"Lưu\". Hai ô \"Từ hồ sơ số\", \"Đến hồ sơ số\" có thể để trống: sau khi xác nhận nhập kho, nhãn M08 "
                 "tự cập nhật.", "Lưu"),
            {"tieu_de": "Nhận đợt bàn giao nhập kho", "trang": "nhap_kho_ds", "menu": "nhap_kho_ds",
             "noi": "Cán bộ lưu trữ lập đợt bàn giao (QT 2719 Điều 11). Đợt có tên bạn ở cột \"Nhận\" thì bạn mở và làm tiếp."},
            {"tieu_de": "Xếp hộp và xác nhận nhập kho", "trang": "nhap_kho_ds", "khop": r"^/ho-so/nhap-kho/\d+/$",
             "chon": "a.btn", "chu": "Xếp hộp và xác nhận",
             "trang_chon": _CHON_DOT, "trang_noi": "Bấm số của đợt có tên bạn ở cột \"Nhận\".",
             "khi": "Nút hiện khi đợt còn hồ sơ chưa xác nhận và bạn có quyền nhập kho.",
             "noi": "Mở đợt, bấm \"Xếp hộp và xác nhận nhập kho\"."},
            {"tieu_de": "Chọn nơi đặt cho từng hồ sơ", "trang": "nhap_kho_ds", "khop": r"^/ho-so/nhap-kho/\d+/xac-nhan/$",
             "chon": ".noi-dat", "chu": None,
             "noi": "Mỗi hồ sơ đặt trong một hộp/cặp/bìa, hoặc để rời tại tầng kệ. Gõ số hộp (hoặc quét), hoặc gõ mã tầng kệ "
                    "(ví dụ VH-D01-K01-T01) nếu để rời. Muốn cùng một nơi cho tất cả thì gõ vào ô \"Một nơi đặt cho tất cả\" "
                    "phía trên rồi bấm \"Điền chỗ trống\". Thiếu nơi đặt thì không nhập được."},
            _nut("nhap_kho_ds", r"^/ho-so/nhap-kho/\d+/xac-nhan/$", "Bấm Xác nhận nhập kho",
                 "Sau khi điền đủ nơi đặt, bấm \"Xác nhận nhập kho\". Sau đó in nhãn hộp (M08) hoặc nhãn QR từng hồ sơ.",
                 "Xác nhận nhập kho", chon="form button.btn-success"),
            {"tieu_de": "Giao và nhận lại tài liệu", "trang": "phieu_ds", "menu": "phieu_ds",
             "noi": "Kiểm tra phiếu yêu cầu, sau khi lãnh đạo duyệt thì giao tài liệu, đối chiếu người nhận và nhận lại khi trả."},
        ],
    },
    {
        "ma": "thoi_han",
        "ten": "Cán bộ lưu trữ: thời hạn và xét hủy",
        "mo_ta": "Gán thời hạn cho hồ sơ cũ, theo dõi hồ sơ hết hạn.",
        "vai_tro": ["CAN_BO_LUU_TRU", "LANH_DAO_LUU_TRU"],
        "buoc": [
            {"tieu_de": "Mở danh sách hồ sơ hết thời hạn", "trang": "het_han", "menu": "dot_xet_huy_ds",
             "noi": "Vào \"Xét hủy\", bấm \"Hồ sơ hết thời hạn\". Thời hạn tính theo năm kết thúc (QĐ 424 Điều 9)."},
            {"tieu_de": "Nhóm cần rà soát", "trang": "het_han", "chon": "a.btn", "chu": "Thời hạn ghi dạng chữ",
             "noi": "Hồ sơ sổ cũ không ghi thời hạn hoặc ghi \"Chưa xác định\" nằm ở đây. Hệ thống không tự đoán thời hạn."},
            {"tieu_de": "Gán mục danh mục cho cả nhóm", "trang": "het_han", "khop": r"^/xet-huy/het-han/$", "chon": ".card", "chu": "Gán thời hạn theo nhóm",
             "khi": "Bảng hiện khi bạn chọn một trong các nhóm cần rà soát và có quyền tiếp nhận.",
             "noi": "Bấm \"Gán mục danh mục\" ở nhóm, chọn mục trong danh mục đã ban hành, ghi căn cứ, xem trước rồi áp dụng.",
             "nhap": ["Tích \"Đã rà soát xong\" chỉ khi bạn đã đối chiếu bìa hồ sơ.", "Gán nhầm thì làm lại với mục đúng; mọi lần sửa đều có nhật ký."]},
            _o("het_han", r"^/ho-so/thoi-han-lo/$", "cach", "Ô: Cách xác định thời hạn",
               "Chọn \"Theo mục danh mục đang hiệu lực\" hoặc \"Nhập tay\". Không có giá trị mặc định: bạn tự chọn."),
            _o("het_han", r"^/ho-so/thoi-han-lo/$", "loai_ho_so", "Ô: Mục danh mục",
               "Chọn mục trong danh mục đã ban hành; hồ sơ được gắn luôn vào loại hồ sơ đó. Bấm vào ô rồi gõ vài chữ để tìm.",
               khi="Dùng khi bạn chọn cách \"Theo mục danh mục\"; chọn \"Nhập tay\" thì dùng ô Thời hạn và Số năm."),
            _o("het_han", r"^/ho-so/thoi-han-lo/$", "can_cu", "Ô: Căn cứ",
               "Ghi căn cứ bạn dựa vào để gán thời hạn.",
               ["Ví dụ: Mục 1203 QĐ 1876/QĐ-NHNo.KH-TH; Theo bìa hồ sơ; Văn bản số ..."]),
            _o("het_han", r"^/ho-so/thoi-han-lo/$", "xong_ra_soat", "Ô: Đã rà soát xong",
               "Tích chỉ khi bạn đã đối chiếu bìa hồ sơ; tích thì nội dung \"Cần rà soát\" được xóa."),
            _nut("het_han", r"^/ho-so/thoi-han-lo/$", "Bấm Xem trước",
                 "Bấm \"Xem trước\" để xem thời hạn mới của từng hồ sơ trước khi áp dụng.", "Xem trước"),
            _nut("het_han", r"^/ho-so/thoi-han-lo/$", "Bấm Áp dụng",
                 "Kiểm tra bảng xem trước rồi bấm \"Áp dụng cho … hồ sơ\". Mỗi hồ sơ ghi một dòng nhật ký.", "Áp dụng cho",
                 chon="button[name=ap_dung]", khi="Nút chỉ hiện sau khi bạn đã bấm Xem trước."),
        ],
    },
    {
        "ma": "nhap_so_cu",
        "ten": "Nhập dữ liệu cũ từ sổ Excel",
        "mo_ta": "Đưa hồ sơ trong sổ cũ vào hệ thống.",
        "vai_tro": ["CAN_BO_LUU_TRU"],
        "buoc": [
            {"tieu_de": "Tải tệp sổ cũ", "trang": "du_lieu_cu", "chon": "input[type=file], form",
             "noi": "Chọn tệp .xlsx đúng bố cục sổ quản lý hồ sơ của chi nhánh. Tệp trùng nội dung với lần đã nhập thì hệ thống chặn."},
            {"tieu_de": "Chọn trang tính và đơn vị", "trang": "du_lieu_cu", "chon": "table", "chu": None,
             "khi": "Hiện sau khi đã tải tệp.",
             "noi": "Tích các trang tính cần nhập. Với mỗi tên đơn vị trong sổ, chọn đơn vị trong hệ thống hoặc \"Bỏ qua\"."},
            {"tieu_de": "Chọn mục danh mục cho dòng thiếu thời hạn (không bắt buộc)", "trang": "du_lieu_cu",
             "chon": "select[name^=muc_]", "chu": None, "khi": "Hiện sau khi đã tải tệp và có danh mục đã ban hành.",
             "noi": "Chỉ nên chọn khi cả trang tính cùng một loại hồ sơ. Mục chỉ áp cho dòng để trống hoặc ghi \"Chưa xác định\"; dòng đã có thời hạn giữ nguyên. Nếu chưa chắc thì để trống."},
            {"tieu_de": "Nhập và rà soát", "trang": "du_lieu_cu", "chon": "button", "chu": "Nhập",
             "noi": "Hồ sơ vào trạng thái \"Đã nộp lưu, chưa vào kho\". Dòng nào thiếu hoặc không đọc được thông tin sẽ ghi \"cần rà soát\" để bạn đối chiếu bìa."},
        ],
    },
    {
        "ma": "khai_thac",
        "ten": "Người cần mượn, khai thác tài liệu",
        "mo_ta": "Lập phiếu yêu cầu khai thác (không cần tài khoản trong mạng nội bộ). Tra cứu hồ sơ phải đăng nhập.",
        "vai_tro": ["NGUOI_SU_DUNG"],
        "dang_nhap": False,
        "buoc": [
            {"tieu_de": "Mở form lập phiếu", "trang": "lap_phieu_cong_khai", "chon": "main form", "chu": None,
             "noi": "Tự ghi tài liệu cần dùng vào phiếu. Người có tài khoản đăng nhập thì tra cứu hồ sơ trước được: Tra cứu hồ sơ, mục Tra cứu toàn chi nhánh."},
            _o("lap_phieu_cong_khai", None, "ho_ten", "Ô: Họ và tên người sử dụng tài liệu", "Gõ họ và tên của bạn."),
            _o("lap_phieu_cong_khai", None, "chuc_vu", "Ô: Chức vụ", "Gõ chức vụ của bạn. Ô này bắt buộc."),
            _o("lap_phieu_cong_khai", None, "don_vi", "Ô: Đơn vị", "Chọn đơn vị công tác của bạn trong danh sách."),
            _o("lap_phieu_cong_khai", None, "so_dien_thoai", "Ô: Số điện thoại liên hệ",
               "Gõ số điện thoại để lưu trữ liên hệ khi cần."),
            _o("lap_phieu_cong_khai", None, "hinh_thuc", "Ô: Hình thức sử dụng",
               "Chọn xem tại chỗ, mang ra hoặc sao chụp trong danh sách."),
            _o("lap_phieu_cong_khai", None, "muc_dich", "Ô: Mục đích sử dụng", "Gõ lý do cần dùng tài liệu."),
            _o("lap_phieu_cong_khai", None, "noi_dung", "Ô: Hồ sơ, tài liệu yêu cầu",
               "Ghi tài liệu cần dùng.", ["Số, ký hiệu, ngày tháng, trích yếu văn bản…"]),
            _o("lap_phieu_cong_khai", None, "so_luong", "Ô: Số lượng",
               "Số lượng đọc, bản sao hoặc hồ sơ mang ra. Phải là số."),
            _o("lap_phieu_cong_khai", None, "da_duyet_van_ban", "Ô: Văn bản/Tờ trình đề nghị đã được lãnh đạo duyệt",
               "Người lập xác nhận trước khi gửi (QT 2719 Đ12 B1). Ô này bắt buộc.",
               ["Ô \"Số, ngày Văn bản/Tờ trình\" ngay phía trên: ghi số và ngày văn bản đề nghị."]),
            _nut("lap_phieu_cong_khai", None, "Bấm Gửi phiếu",
                 "Bấm \"Gửi phiếu\". Lưu trữ kiểm tra, lãnh đạo duyệt. Ô báo đỏ thì sửa rồi gửi lại.", "Gửi phiếu"),
            {"tieu_de": "Theo dõi và trả tài liệu", "trang": "lap_phieu_cong_khai", "chon": "body", "chu": None,
             "noi": "Sau khi được duyệt, đến nhận tại lưu trữ. Trả đúng hạn và nhờ người quản lý kho nhận lại."},
        ],
    },
    {
        "ma": "quan_tri",
        "ten": "Quản trị hệ thống",
        "mo_ta": "Đơn vị, tài khoản, vai trò, nhật ký.",
        "vai_tro": ["QUAN_TRI_HE_THONG"],
        "buoc": [
            {"tieu_de": "Cơ cấu đơn vị", "trang": "don_vi_ds", "menu": "don_vi_ds",
             "noi": "Thêm hoặc sửa đơn vị, phòng theo cơ cấu thực tế của chi nhánh."},
            {"tieu_de": "Tài khoản người dùng", "trang": "nguoi_dung_ds", "menu": "nguoi_dung_ds",
             "noi": "Thêm tài khoản, chọn đơn vị, giao vai trò theo nguyên tắc tối thiểu cần thiết. Tài khoản mới phải đổi mật khẩu khi đăng nhập lần đầu."},
            {"tieu_de": "Vai trò và quyền", "trang": "vai_tro_ds", "menu": "vai_tro_ds",
             "noi": "Xem và chỉnh quyền của từng vai trò. Kiểm soát, phê duyệt, duyệt xóa hồ sơ là các quyền riêng."},
            {"tieu_de": "Danh mục hồ sơ", "trang": "danh_muc_ds", "menu": "danh_muc_ds",
             "noi": "Có văn bản sửa đổi: mở danh mục đang hiệu lực, bấm \"Lập bản sửa đổi, bổ sung\", sửa các dòng thay đổi đối chiếu bản giấy rồi bấm \"Ghi nhận ban hành\"."},
            {"tieu_de": "Nhật ký hệ thống", "trang": "nhat_ky_ds", "menu": "nhat_ky_ds",
             "noi": "Xem và kiểm tra toàn vẹn nhật ký. Người dùng thường không sửa được nhật ký."},
            {"tieu_de": "Xóa dữ liệu", "trang": "xoa_quan_tri", "menu": "xoa_quan_tri",
             "noi": "Nút Xóa có ở mọi danh sách và trang chi tiết. Trang này xóa nhiều dòng một lần. Dữ liệu đã phê duyệt phải ghi lý do."},
        ],
    },
]


def du_lieu_cho_giao_dien(nguoi_dung):
    """Danh sách hướng dẫn kèm địa chỉ đã dịch, và mã vai trò của người dùng để đánh dấu "vai trò của bạn"."""
    from apps.thuc_hanh import tinh_huong

    from . import thuc_hanh
    from .phan_quyen import phan_cong_hieu_luc

    cua_ban = {pc.vai_tro.ma for pc in phan_cong_hieu_luc(nguoi_dung)}
    ds = []
    for g in HUONG_DAN:
        buoc = []
        for b in g["buoc"]:
            url = reverse(b["trang"])
            buoc.append({
                "tieu_de": b["tieu_de"], "noi": b["noi"], "nhap": b.get("nhap", []), "khi": b.get("khi", ""),
                "url": url, "khop": b.get("khop") or "^" + url + "$",
                "chon": (f'.menu-ben a.muc[href="{reverse(b["menu"])}"]' if b.get("menu") else b.get("chon", "")),
                "chu": b.get("chu") or "",
                "trang_chon": b.get("trang_chon", ""), "trang_chu": b.get("trang_chu", ""),
                "trang_noi": b.get("trang_noi", ""),
            })
        ds.append({"ma": g["ma"], "ten": g["ten"], "mo_ta": g["mo_ta"], "buoc": buoc,
                   "thuc_hanh": reverse("thuc_hanh", args=[g["ma"]]) if g["ma"] in thuc_hanh.THUC_HANH else "",
                   "thuc_hanh_that": reverse("thuc_hanh_bat_dau", args=[g["ma"]])
                   if g["ma"] in tinh_huong.TINH_HUONG and nguoi_dung.is_authenticated else "",
                   "cua_ban": bool(cua_ban & set(g["vai_tro"])),
                   "can_dang_nhap": g.get("dang_nhap", True)})
    ds.sort(key=lambda g: not g["cua_ban"])
    return ds
