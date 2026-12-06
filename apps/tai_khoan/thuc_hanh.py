"""Thực hành mô phỏng (người dùng yêu cầu 06/12/2026, chọn cách "mô phỏng, không lưu").

Màn hình giả lập chạy hoàn toàn trong trình duyệt: người dùng gõ và bấm thật theo từng bước, nhưng không có yêu cầu nào
gửi về máy chủ nên không ghi gì vào kho, số, nhật ký hay thống kê. Đóng trang hoặc tải lại là mất hết.

Dữ liệu ở đây là dữ liệu giả (không dùng dữ liệu khách hàng). Các nhãn nút, tên ô lấy theo giao diện thật. Không đặt
số hiệu, ký hiệu hay thời hạn bảo quản thật: chỗ nào cần thì để người học tự gõ.

Mỗi bước (màn hình):
- man: tên màn hình giả lập (giống đường dẫn trên trang thật).
- tieu_de, noi: lời hướng dẫn bên cạnh.
- bang: (không bắt buộc) {"cot": [...], "dong": [[...], ...]} để xem.
- truong: các ô phải nhập: {ten, nhan, kieu: chu|so|ngay|chon, mau, tuy_chon}. "mau" chỉ là ví dụ gợi ý, không điền sẵn.
- nut: các nút; đúng một nút có dung=True, các nút khác là nút dễ bấm nhầm kèm lời nhắc "sai".
"""

THUC_HANH = {
    "lap_ho_so": {
        "ten": "Lập hồ sơ ở phòng",
        "buoc": [
            {"man": "Hồ sơ đang lập", "tieu_de": "Mở hồ sơ mới",
             "noi": "Hồ sơ được mở ngay khi bắt đầu công việc. Bấm \"Mở hồ sơ mới\".",
             "bang": {"cot": ["Tiêu đề", "Trạng thái"], "dong": []},
             "nut": [{"nhan": "Mở hồ sơ mới", "dung": True}]},
            {"man": "Mở hồ sơ mới", "tieu_de": "Nhập tiêu đề và chọn loại hồ sơ",
             "noi": "Tiêu đề là nội dung công việc. Loại hồ sơ chọn theo danh mục, thời hạn bảo quản tự lấy theo mục đó. Không ghi ký hiệu (mã hồ sơ), cán bộ lưu trữ ghi khi tiếp nhận.",
             "truong": [
                 {"ten": "tieu_de", "nhan": "Tiêu đề hồ sơ", "kieu": "chu", "mau": "Hồ sơ tập huấn nghiệp vụ năm 2026"},
                 {"ten": "loai", "nhan": "Loại hồ sơ (theo danh mục)", "kieu": "chon",
                  "tuy_chon": ["Mục mẫu 1 (giả lập)", "Mục mẫu 2 (giả lập)", "Mục mẫu 3 (giả lập)"]}],
             "nut": [{"nhan": "Mở hồ sơ", "dung": True},
                     {"nhan": "Hủy", "sai": "Bạn vừa bấm Hủy, hồ sơ sẽ không được mở. Bấm \"Mở hồ sơ\"."}]},
            {"man": "Hồ sơ › Mục lục văn bản (M02)", "tieu_de": "Thêm văn bản",
             "noi": "Mỗi khi có văn bản mới, mở \"Thêm văn bản\" và ghi. Ghi nhầm thì bấm \"Bỏ dòng\" ở cuối dòng đó.",
             "truong": [
                 {"ten": "stt", "nhan": "Số thứ tự (không trùng trong hồ sơ)", "kieu": "so", "mau": "1"},
                 {"ten": "so_ky_hieu", "nhan": "Số, ký hiệu văn bản", "kieu": "chu", "mau": "Số 15 (số giả)"},
                 {"ten": "ngay", "nhan": "Ngày tháng văn bản", "kieu": "ngay", "mau": "15/03/2026"},
                 {"ten": "trich_yeu", "nhan": "Trích yếu nội dung", "kieu": "chu", "mau": "Kế hoạch tập huấn"},
                 {"ten": "so_to", "nhan": "Số tờ", "kieu": "so", "mau": "3"}],
             "nut": [{"nhan": "Thêm văn bản", "dung": True}]},
            {"man": "Hồ sơ › Kết thúc hồ sơ (M03)", "tieu_de": "Kết thúc hồ sơ",
             "noi": "Khi công việc xong, ghi thời gian bắt đầu, kết thúc và tổng số tờ. Hồ sơ dày quá 5 cm thì tách tập.",
             "truong": [
                 {"ten": "bat_dau", "nhan": "Thời gian bắt đầu", "kieu": "ngay", "mau": "03/2026"},
                 {"ten": "ket_thuc", "nhan": "Thời gian kết thúc", "kieu": "ngay", "mau": "03/2026"},
                 {"ten": "tong_to", "nhan": "Số tờ", "kieu": "so", "mau": "3"}],
             "nut": [{"nhan": "Kết thúc hồ sơ", "dung": True}]},
            {"man": "Hồ sơ đang lập", "tieu_de": "Nộp lưu",
             "noi": "Hồ sơ đã kết thúc. Bấm \"Nộp lưu\" để đưa vào đợt nộp lưu của đơn vị. \"Chỉ in\" là in giấy mà không lưu lên hệ thống.",
             "bang": {"cot": ["Tiêu đề", "Trạng thái"], "dong": [["Hồ sơ tập huấn nghiệp vụ năm 2026", "Đã kết thúc"]]},
             "nut": [{"nhan": "Chỉ in", "sai": "\"Chỉ in\" không đưa hồ sơ vào hệ thống. Muốn nộp lưu thì bấm \"Nộp lưu\"."},
                     {"nhan": "Nộp lưu", "dung": True}]},
            {"man": "Nộp lưu › Đợt của đơn vị", "tieu_de": "Gửi lưu trữ",
             "noi": "Kiểm tra danh sách trong đợt rồi bấm \"Gửi lưu trữ\". Sau đó in Mục lục M04, Biên bản M05, ký và tải bản quét lên. Lưu trữ không nhận hồ sơ chưa đầy đủ, chưa biên mục.",
             "bang": {"cot": ["Tiêu đề", "Số tờ"], "dong": [["Hồ sơ tập huấn nghiệp vụ năm 2026", "3"]]},
             "nut": [{"nhan": "Hủy dòng", "sai": "\"Hủy dòng\" bỏ hồ sơ khỏi đợt. Muốn gửi thì bấm \"Gửi lưu trữ\"."},
                     {"nhan": "Gửi lưu trữ", "dung": True}]},
        ],
    },
    "luu_tru_nhap": {
        "ten": "Cán bộ lưu trữ: tiếp nhận và nhập",
        "buoc": [
            {"man": "Nộp lưu › Danh sách đợt", "tieu_de": "Tìm đợt đang chờ nhập",
             "noi": "Vào \"Nộp lưu\", đợt ở trạng thái \"Chờ lưu trữ tiếp nhận\". Bấm vào đợt để mở.",
             "bang": {"cot": ["Đơn vị", "Trạng thái", "Số hồ sơ"], "dong": [["Phòng mẫu (giả lập)", "Chờ lưu trữ tiếp nhận", "2"]]},
             "nut": [{"nhan": "Mở đợt", "dung": True}]},
            {"man": "Nộp lưu › Đợt › Tiếp nhận", "tieu_de": "Tạo phông",
             "noi": "Mỗi đơn vị (chi nhánh) là một phông. Chưa có phông thì tạo ngay tại trang này. Số phông do lưu trữ quy định, hệ thống không tự đặt.",
             "truong": [{"ten": "so_phong", "nhan": "Số phông", "kieu": "chu", "mau": "Số do lưu trữ quy định"},
                        {"ten": "ten_phong", "nhan": "Tên phông", "kieu": "chu", "mau": "Tên đơn vị"}],
             "nut": [{"nhan": "Tạo phông", "dung": True}]},
            {"man": "Nộp lưu › Đợt › Tiếp nhận", "tieu_de": "Ghi ký hiệu thông tin cho từng hồ sơ",
             "noi": "Ký hiệu là mã của hồ sơ. Không trùng trong cùng đơn vị, mỗi tập có ký hiệu riêng, ngắn, không dấu, không khoảng trắng vì sẽ in trên nhãn QR. Hệ thống không tự đặt ký hiệu: xem gợi ý và ký hiệu đã dùng gần đây ở mục \"Cách ghi ký hiệu thông tin\" trên trang thật.",
             "truong": [{"ten": "ma_1", "nhan": "Ký hiệu hồ sơ 1: Hồ sơ mẫu A", "kieu": "chu", "mau": "Tự đặt, ví dụ MAU-A-01", "khong_dau": True},
                        {"ten": "ma_2", "nhan": "Ký hiệu hồ sơ 2: Hồ sơ mẫu B", "kieu": "chu", "mau": "Tự đặt, không trùng ô trên", "khong_dau": True, "khac": "ma_1"}],
             "nut": [{"nhan": "Lưu ký hiệu", "dung": True}]},
            {"man": "Nộp lưu › Đợt › Tiếp nhận", "tieu_de": "Số quản lý và hồ sơ số",
             "noi": "Hệ thống gợi ý số tiếp theo trong phông, bạn sửa được. Hệ thống chặn số đã dùng.",
             "truong": [{"ten": "so_ql", "nhan": "Số quản lý hồ sơ 1", "kieu": "so", "mau": "1"},
                        {"ten": "ho_so_so", "nhan": "Hồ sơ số", "kieu": "so", "mau": "1"}],
             "nut": [{"nhan": "Lưu số", "dung": True}]},
            {"man": "Nộp lưu › Đợt › Tiếp nhận", "tieu_de": "Xác nhận nhập, chuyển kiểm soát",
             "noi": "Đợt chuyển cho một cán bộ lưu trữ khác kiểm soát. Nhập sai thì nhờ người kiểm soát trả lại. Chưa đạt từ đầu thì \"Trả lại đơn vị\" kèm lý do.",
             "nut": [{"nhan": "Trả lại đơn vị", "sai": "\"Trả lại đơn vị\" cần ghi lý do và gửi đợt về phòng. Hồ sơ đã nhập xong thì bấm \"Xác nhận nhập, chuyển kiểm soát\"."},
                     {"nhan": "Xác nhận nhập, chuyển kiểm soát", "dung": True}]},
        ],
    },
    "kiem_soat": {
        "ten": "Cán bộ lưu trữ: kiểm soát",
        "buoc": [
            {"man": "Nộp lưu › Danh sách đợt", "tieu_de": "Tìm đợt chờ kiểm soát",
             "noi": "Lọc \"Lưu trữ đã nhập, chờ kiểm soát\" hoặc mở từ Việc cần làm. Bạn phải là người khác người đã nhập, đã lập hoặc đã gửi đợt này.",
             "bang": {"cot": ["Đơn vị", "Trạng thái", "Người nhập"], "dong": [["Phòng mẫu (giả lập)", "Chờ kiểm soát", "Cán bộ khác (giả lập)"]]},
             "nut": [{"nhan": "Mở đợt", "dung": True}]},
            {"man": "Nộp lưu › Đợt", "tieu_de": "Đối chiếu ký hiệu, phông, số",
             "noi": "Xem từng dòng với hồ sơ thực tế. Hồ sơ nào không nhận thì bấm \"Hủy\" ở dòng đó và ghi lý do. Ở đây mọi dòng đều khớp.",
             "bang": {"cot": ["Tiêu đề", "Ký hiệu", "Số quản lý", "Phông"], "dong": [["Hồ sơ mẫu A", "MAU-A-01", "1", "Phông mẫu"], ["Hồ sơ mẫu B", "MAU-B-02", "2", "Phông mẫu"]]},
             "nut": [{"nhan": "Hủy dòng", "sai": "Các dòng đều khớp hồ sơ thực tế nên không cần hủy. Bấm \"Đã đối chiếu xong\"."},
                     {"nhan": "Đã đối chiếu xong", "dung": True}]},
            {"man": "Nộp lưu › Đợt › Kiểm soát", "tieu_de": "Đạt hoặc trả lại",
             "noi": "Đạt: bấm \"Kiểm soát đạt, chuyển phê duyệt\". Chưa đạt: ghi lý do rồi bấm \"Trả lại cán bộ nhập\", lý do là bắt buộc. Lần này hồ sơ đạt.",
             "nut": [{"nhan": "Trả lại cán bộ nhập", "sai": "Trả lại cần có lý do và chỉ dùng khi chưa đạt. Hồ sơ này đạt nên bấm \"Kiểm soát đạt, chuyển phê duyệt\"."},
                     {"nhan": "Kiểm soát đạt, chuyển phê duyệt", "dung": True}]},
        ],
    },
    "lanh_dao": {
        "ten": "Lãnh đạo lưu trữ: phê duyệt",
        "buoc": [
            {"man": "Nộp lưu › Đợt", "tieu_de": "Phê duyệt đợt nộp lưu",
             "noi": "Khung hiện khi đợt đã qua kiểm soát. Bạn không duyệt đợt do chính mình nhập, lập hoặc gửi. Duyệt xong thì hồ sơ \"đã phê duyệt nộp lưu\" và được nhập kho. Chưa duyệt: ghi lý do và trả lại kiểm soát.",
             "bang": {"cot": ["Tiêu đề", "Ký hiệu"], "dong": [["Hồ sơ mẫu A", "MAU-A-01"], ["Hồ sơ mẫu B", "MAU-B-02"]]},
             "nut": [{"nhan": "Trả lại kiểm soát", "sai": "Trả lại cần lý do và chỉ dùng khi chưa duyệt. Đợt này đạt nên bấm \"Phê duyệt\"."},
                     {"nhan": "Phê duyệt", "dung": True}]},
            {"man": "Đề xuất xóa hồ sơ", "tieu_de": "Duyệt đề xuất xóa hồ sơ",
             "noi": "Hồ sơ đã duyệt hoặc đã vào kho chỉ xóa khi cán bộ lưu trữ đề xuất kèm lý do và bạn duyệt. Không duyệt thì bắt buộc ghi lý do. Xóa xong hồ sơ biến khỏi danh sách, dữ liệu và nhật ký vẫn giữ.",
             "bang": {"cot": ["Hồ sơ", "Lý do đề xuất"], "dong": [["Hồ sơ mẫu C", "Nhập nhầm tiêu đề (giả lập)"]]},
             "truong": [{"ten": "ly_do", "nhan": "Lý do (bắt buộc nếu không duyệt)", "kieu": "chu", "mau": "Tự ghi lý do"}],
             "nut": [{"nhan": "Không duyệt", "dung": True},
                     {"nhan": "Duyệt xóa", "sai": "Để tập, hãy thử \"Không duyệt\" và ghi lý do. Ngoài thực tế, \"Duyệt xóa\" là xóa hồ sơ khỏi danh sách."}]},
        ],
    },
}


def danh_sach():
    """Mã các vai trò có thực hành, dùng để hiện nút "Thực hành"."""
    return set(THUC_HANH)


def _lap_ho_so_cong_khai():
    """Lập hồ sơ không cần tài khoản: cùng các bước, thêm họ tên và số điện thoại tự khai, bỏ bước Gửi lưu trữ (cần tài khoản)."""
    import copy

    buoc = copy.deepcopy(THUC_HANH["lap_ho_so"]["buoc"][:5])
    buoc[1]["noi"] += " Người chưa có tài khoản tự ghi họ tên và số điện thoại để lưu trữ liên hệ."
    buoc[1]["truong"] += [
        {"ten": "ho_ten", "nhan": "Họ tên người lập", "kieu": "chu", "mau": "Họ tên của bạn"},
        {"ten": "sdt", "nhan": "Số điện thoại", "kieu": "so", "mau": "Chỉ gõ chữ số"}]
    buoc[4]["noi"] += " Gửi lưu trữ cần tài khoản có quyền, bước này dừng ở đây."
    return {"ten": "Lập hồ sơ không cần tài khoản", "buoc": buoc}


THUC_HANH["cong_khai_lap_ho_so"] = _lap_ho_so_cong_khai()
THUC_HANH["cong_khai_phieu"] = {
    "ten": "Tra cứu và lập phiếu yêu cầu khai thác",
    "buoc": [
        {"man": "Tra cứu hồ sơ", "tieu_de": "Tìm hồ sơ cần dùng",
         "noi": "Gõ từ khóa (ít nhất 2 ký tự), có thể thêm năm kết thúc, rồi bấm \"Tìm\". Người chưa đăng nhập chỉ thấy mã, tiêu đề, năm, đơn vị, thời hạn.",
         "truong": [{"ten": "q", "nhan": "Từ khóa", "kieu": "chu", "mau": "Tiêu đề hoặc mã hồ sơ"}],
         "nut": [{"nhan": "Tìm", "dung": True}]},
        {"man": "Tra cứu hồ sơ › Kết quả", "tieu_de": "Chọn hồ sơ rồi lập phiếu",
         "noi": "Đánh dấu hồ sơ cần dùng, rồi bấm \"Lập phiếu yêu cầu cho hồ sơ đã chọn\".",
         "bang": {"cot": ["Mã", "Tiêu đề", "Năm"], "dong": [["(mã giả)", "Hồ sơ mẫu A", "2024"], ["(mã giả)", "Hồ sơ mẫu B", "2025"]]},
         "truong": [{"ten": "chon_hs", "nhan": "Hồ sơ cần dùng", "kieu": "chon", "tuy_chon": ["Hồ sơ mẫu A", "Hồ sơ mẫu B"]}],
         "nut": [{"nhan": "Lập phiếu yêu cầu cho hồ sơ đã chọn", "dung": True}]},
        {"man": "Lập phiếu yêu cầu sử dụng tài liệu", "tieu_de": "Tự khai thông tin rồi gửi phiếu",
         "noi": "Tự ghi họ tên, đơn vị, số điện thoại. Phiếu gửi người quản lý kho kiểm tra, Lãnh đạo lưu trữ duyệt. Khi nhận tài liệu, người quản lý kho đối chiếu người dùng và bạn ký biên bản giao nhận.",
         "truong": [{"ten": "ho_ten", "nhan": "Họ tên", "kieu": "chu", "mau": "Họ tên của bạn"},
                    {"ten": "don_vi", "nhan": "Đơn vị, phòng", "kieu": "chu", "mau": "Phòng bạn đang công tác"},
                    {"ten": "sdt", "nhan": "Số điện thoại", "kieu": "so", "mau": "Chỉ gõ chữ số"},
                    {"ten": "muc_dich", "nhan": "Mục đích sử dụng", "kieu": "chu", "mau": "Ví dụ: đối chiếu số liệu"}],
         "nut": [{"nhan": "Quay lại tra cứu", "sai": "Quay lại sẽ bỏ phiếu đang ghi. Điền đủ rồi bấm \"Gửi phiếu\"."},
                 {"nhan": "Gửi phiếu", "dung": True}]},
    ],
}
