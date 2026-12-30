"""Nội dung hướng dẫn nghiệp vụ của Trợ lý lưu trữ.

Chỉ tóm tắt các bước làm trên hệ thống và dẫn đúng điều khoản mà mã nguồn đã áp dụng (QT 2719/QTr-NHNo-VP,
QĐ 424/QyĐ-HĐTV-VP, QĐ 1876/QĐ-NHNo.KH-TH). Không thêm quy định mới. Sửa nội dung ở đây thì phải đối chiếu
văn bản gốc; mỗi mục ghi "can_cu" để người đọc tự kiểm tra.
"""

CHU_Y = "Đây là tóm tắt để làm trên hệ thống; khi cần căn cứ chính xác, đối chiếu văn bản gốc."

CHU_DE = [
    {
        "ma": "nop_luu",
        "tu_khoa": ["nop luu", "giao nop", "nop ho so", "m04", "m05", "muc luc ho so nop luu"],
        "ten": "Nộp lưu hồ sơ vào lưu trữ",
        "can_cu": "QT 2719 Điều 5, Điều 6",
        "buoc": [
            "Đơn vị lập hồ sơ theo QT 2719 Điều 5 (hồ sơ dày quá 5 cm thì tách tập, mỗi tập là một đơn vị bảo quản).",
            "Vào Nộp lưu, bấm Lập đợt nộp lưu, thêm từng hồ sơ hoặc nhập từ tệp.",
            "In Mục lục hồ sơ nộp lưu (M04) và Biên bản giao nhận (M05), ký rồi tải bản quét lên đợt.",
            "Bấm Gửi để chuyển cho lưu trữ. Cán bộ lưu trữ kiểm tra, tiếp nhận hoặc trả lại.",
            "Lưu trữ không nhận hồ sơ chưa đầy đủ, chưa biên mục (QT 2719 Điều 6).",
        ],
        "nut": [("Mở Đợt nộp lưu", "dot_nop_luu_ds", None)],
    },
    {
        "ma": "nhap_kho",
        "tu_khoa": ["nhap kho", "xep kho", "dua vao kho", "xep len ke", "m06", "m07", "m10", "nhan hop", "m08"],
        "ten": "Nhập kho và xếp hồ sơ lên kệ",
        "can_cu": "QT 2719 Điều 11, mẫu M06, M07, M08, M10",
        "buoc": [
            "Cán bộ lưu trữ lập đợt bàn giao nhập kho cho người quản lý kho (Biên bản M06, Mục lục M07).",
            "Người quản lý kho xác nhận và chọn nơi đặt cho từng hồ sơ: số hộp/cặp/bìa, hoặc mã tầng kệ nếu để rời.",
            "Đợt được ghi vào Sổ bàn giao nhập kho (M10).",
            "In nhãn hộp (M08) hoặc nhãn QR từng hồ sơ để dán.",
            "Hồ sơ cũ đã nằm sẵn trên kệ thì dùng Nhập vào kho từ Excel.",
        ],
        "nut": [("Mở Nhập kho", "nhap_kho_ds", ("ho_so.tiep_nhan", "kho.nhap_kho")),
                ("Nhập từ tệp Excel", "nhap_kho_tu_tep", ("ho_so.nhap_du_lieu_cu",))],
    },
    {
        "ma": "khai_thac",
        "tu_khoa": ["muon", "muon ho so", "khai thac", "su dung tai lieu", "phieu yeu cau", "tra ho so", "tra tai lieu",
                    "m13", "m14", "m12", "sao chup", "doc tai cho"],
        "ten": "Mượn, sử dụng tài liệu lưu trữ",
        "can_cu": "QT 2719 Điều 12 (mẫu M12, M13, M14); QĐ 424 Điều 14",
        "buoc": [
            "Lập Phiếu yêu cầu sử dụng tài liệu (M13), chọn hồ sơ và hình thức, rồi gửi.",
            "Người quản lý kho kiểm tra phiếu so với văn bản, tờ trình và giấy tờ (QĐ 424 Điều 14 khoản 2).",
            "Lãnh đạo có thẩm quyền duyệt phiếu.",
            "Người quản lý kho giao tài liệu, đối chiếu người nhận, lập Biên bản giao nhận (M14) và ghi Sổ M12.",
            "Khi trả, người quản lý kho kiểm tra từng tờ và tình trạng tài liệu rồi ghi nhận lại (QT 2719 Điều 12).",
        ],
        "nut": [("Mở Phiếu yêu cầu", "phieu_ds", None), ("Lập phiếu mới", "phieu_them", None)],
    },
    {
        "ma": "xet_huy",
        "tu_khoa": ["huy", "xet huy", "tieu huy", "huy ho so", "het han", "hoi dong", "m16", "m17"],
        "ten": "Xét hủy tài liệu hết thời hạn bảo quản",
        "can_cu": "QT 2719 Điều 13 (mẫu M16 đến M21); QĐ 424 Điều 9, 17, 18",
        "buoc": [
            "Xem danh sách hồ sơ đã hết thời hạn bảo quản (thời hạn theo QĐ 424 Điều 9 và Danh mục hồ sơ).",
            "Lập đợt xét hủy, đưa hồ sơ vào Danh mục tài liệu hết thời hạn (M16) và lập thuyết minh (M17).",
            "Trình người có thẩm quyền; thêm thành viên Hội đồng và gắn tài khoản để từng người xem danh mục, cho ý "
            "kiến; tổng hợp ý kiến theo đa số vào biên bản M18 (QĐ 424 Điều 17).",
            "Có quyết định hủy thì thực hiện hủy và ghi kết quả; hồ sơ về việc hủy được lưu tối thiểu 20 năm "
            "(QĐ 424 Điều 18 khoản 5).",
            "Hồ sơ vĩnh viễn không bao giờ được đưa vào xét hủy.",
        ],
        "nut": [("Hồ sơ hết hạn", "het_han", ("xet_huy.lap", "xet_huy.thuc_hien", "xet_huy.xem")),
                ("Đợt xét hủy", "dot_xet_huy_ds", ("xet_huy.lap", "xet_huy.thuc_hien", "xet_huy.xem"))],
    },
    {
        "ma": "thoi_han",
        "tu_khoa": ["tinh thoi han", "thoi han tinh", "cach tinh", "het han tinh", "thoi han bao quan"],
        "ten": "Cách tính thời hạn bảo quản",
        "can_cu": "QĐ 424 Điều 9 khoản 3; Danh mục hồ sơ QĐ 1876",
        "buoc": [
            "Thời hạn bảo quản lấy theo Danh mục hồ sơ, tài liệu lưu trữ của chi nhánh (QĐ 1876).",
            "Thời hạn tính theo năm kể từ năm kết thúc công việc (QĐ 424 Điều 9 khoản 3).",
            "Chi nhánh tính đủ trọn N năm, bắt đầu từ 01/01 năm sau năm kết thúc. Ví dụ hồ sơ kết thúc năm 2013, "
            "thời hạn 20 năm: hết hạn ngày 31/12/2033, đưa vào xét hủy từ năm 2034.",
            "Hồ sơ chưa có thời hạn hoặc cần rà soát thì hệ thống không tự tính năm hết hạn.",
        ],
        "nut": [("Danh mục hồ sơ", "danh_muc_ds", None)],
    },
    {
        "ma": "sua_danh_muc",
        "tu_khoa": ["sua doi danh muc", "bo sung danh muc", "sua danh muc", "cap nhat danh muc", "van ban sua doi"],
        "ten": "Cập nhật danh mục khi có văn bản sửa đổi, bổ sung",
        "can_cu": "Quyết định sửa đổi, bổ sung danh mục của Giám đốc chi nhánh",
        "buoc": [
            "Mở danh mục đang hiệu lực, bấm \"Lập bản sửa đổi, bổ sung\" và nhập thông tin văn bản mới.",
            "Thêm, sửa hoặc bỏ những dòng văn bản thay đổi; các dòng khác đã được chép sẵn.",
            "Đối chiếu với bản giấy rồi bấm \"Ghi nhận ban hành\". Quản trị hệ thống được tự ghi nhận; cán bộ lưu trữ nhập "
            "thì phải do người khác ghi nhận.",
        ],
        "nut": [("Danh mục hồ sơ", "danh_muc_ds", ("danh_muc.quan_ly",))],
    },
    {
        "ma": "kiem_ke",
        "tu_khoa": ["kiem ke", "kiem tra kho", "doi chieu kho"],
        "ten": "Kiểm kê kho",
        "can_cu": "QĐ 424 Điều 10",
        "buoc": [
            "Lập đợt kiểm kê theo kho hoặc theo dãy, kệ.",
            "Quét QR hoặc đánh dấu từng hồ sơ: có, thiếu, hư hỏng, thừa.",
            "Hoàn tất đợt và in biên bản kiểm kê.",
        ],
        "nut": [("Mở Kiểm kê", "kiem_ke_ds", ("kiem_ke.xem", "kiem_ke.thuc_hien"))],
    },
    {
        "ma": "dieu_chuyen",
        "tu_khoa": ["dieu chuyen", "chuyen kho", "chuyen hop", "sap nhap", "chia tach", "chuyen don vi"],
        "ten": "Điều chuyển hồ sơ",
        "can_cu": "QĐ 424 Điều 35 đến 37 (trường hợp tổ chức lại)",
        "buoc": [
            "Lập đợt điều chuyển, chọn loại: chuyển hộp trong kho, chuyển sang đơn vị khác khi sáp nhập hoặc chia "
            "tách, hoặc chuyển sang kho khác.",
            "Thêm hồ sơ hoặc hộp vào đợt, trình duyệt.",
            "Xác nhận điều chuyển; hệ thống ghi lại nơi cũ và nơi mới.",
        ],
        "nut": [("Mở Điều chuyển", "dieu_chuyen_ds", ("dieu_chuyen.lap", "dieu_chuyen.xac_nhan"))],
    },
]

TU_HOI_CACH = ["cach", "huong dan", "thu tuc", "quy trinh", "lam sao", "lam the nao", "nhu the nao", "the nao",
               "can nhung gi", "cac buoc", "can gi", "phai lam", "lam gi de", "muon"]
