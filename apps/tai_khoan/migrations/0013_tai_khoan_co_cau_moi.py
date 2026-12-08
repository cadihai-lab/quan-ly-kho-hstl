"""Tài khoản theo cơ cấu tổ chức mới (chi nhánh yêu cầu 08/12/2026).

- Mỗi phòng nghiệp vụ (6 phòng chi nhánh tỉnh, 24 phòng chi nhánh loại II): 1 tài khoản Cán bộ lập hồ sơ, phạm vi phòng đó.
- Mỗi chi nhánh loại II: .luutru và .kiemsoat (Cán bộ lưu trữ: quy trình 3 cấp cần quyền kiểm soát hồ sơ nộp lưu của vai trò
  này; hệ thống chặn tự kiểm soát hồ sơ mình nhập) và .lanhdao (Lãnh đạo lưu trữ), phạm vi chi nhánh gồm đơn vị con.

Chỉ lưu bản băm mật khẩu tạm (PBKDF2); mật khẩu tạm được giao cho chi nhánh ngoài kho mã. Tài khoản phải đổi mật khẩu ở lần
đăng nhập đầu. Bỏ qua nếu CSDL không có đơn vị 4700 (cài mới, kiểm thử) hoặc tên đăng nhập đã có.
"""
import datetime

from django.db import migrations

VAN_BAN = "Tạo theo cơ cấu tổ chức chi nhánh gửi 08/12/2026"

# (tên đăng nhập, họ tên hiển thị, mã đơn vị = phạm vi, vai trò, bản băm mật khẩu tạm)
TAI_KHOAN = [
    ('ktnq', 'Phòng Kế toán và Ngân quỹ (tài khoản lập hồ sơ)', 'KTNQ', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$dMXifkZpUtu6qxSpnQdDNm$QNBn2kqM0Kg0DFfzSU5PFaZFPLxld0A5xeOxggjRBIo='),
    ('khdn', 'Phòng Khách hàng Doanh nghiệp (tài khoản lập hồ sơ)', 'KHDN', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$giUbt1mCyZO4hmkIgPjDHz$VaGzamiykT6FpDlaZzO/0BjmVQooW6mL+Cuh7+Stf2g='),
    ('khcn', 'Phòng Khách hàng Cá nhân (tài khoản lập hồ sơ)', 'KHCN', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$VT5j8ZwBXdJYLVtJdYFUnq$AuIpm8jMgiPOnuzqBxSb/GtciQKKtg8CUQZHDAtWS+Y='),
    ('ktgs', 'Phòng Kiểm tra, giám sát nội bộ (tài khoản lập hồ sơ)', 'KTGS', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$roIdaZWZPuZL7e9Rxyz01H$7wxsfpYbhqxmpkW/Uab5O5VleQqWxl+iOTvAwVEi8eM='),
    ('khqlrr', 'Phòng Kế hoạch và Quản lý rủi ro (tài khoản lập hồ sơ)', 'KHQLRR', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$Pv0CCLLIr1H13DyIyzJPBI$8XaA/YFPsYFU933f/HV09uNxZkbfiDr3gd1o+mjawvY='),
    ('th', 'Phòng Tổng hợp (tài khoản lập hồ sơ)', 'TH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$h0XDuBOtqI4UyEY6YwCV05$R8Z15ZRejpTvoTfsDsjYZKgMztubLzvLNXTdBEu0x9A='),
    ('nt.kh', 'Phòng Khách hàng - Chi nhánh Nha Trang Khánh Hòa (tài khoản lập hồ sơ)', '4701-KH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$8g26FBpzhifiBTcnOI7wW5$hl2OAwv/dDjpZdI7nJsXHLSi1YnpenZLwqBYdkjGzhY='),
    ('nt.ktnq', 'Phòng Kế toán và Ngân quỹ - Chi nhánh Nha Trang Khánh Hòa (tài khoản lập hồ sơ)', '4701-KTNQ', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$BhMEHFlrIJ9dF2UbPFUbPu$Ie+VEaSrCnAtf4rREnuWSMRPdaDYtmqUC2t5uNbScOU='),
    ('nt.luutru', 'Cán bộ lưu trữ - Chi nhánh Nha Trang Khánh Hòa', '4701', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$mRR8nF5AJEGVBTzQrhLFtN$aRvw+inOJblMrvLZr02nIK28TgJ3ZbjTHzpyJDFPO10='),
    ('nt.kiemsoat', 'Kiểm soát lưu trữ - Chi nhánh Nha Trang Khánh Hòa', '4701', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$lOHboyKJrmpdLbI0E8qLGV$oU+vU2i+nneOGduVUwtN7HGrgUz9+8h+Skc9EuKb6aA='),
    ('nt.lanhdao', 'Lãnh đạo - Chi nhánh Nha Trang Khánh Hòa', '4701', 'LANH_DAO_LUU_TRU', 'pbkdf2_sha256$1000000$aGnQlvYgZJ6eP1WVwZmxhl$H23w7fBwZ944bAefBBlCQFvlmvEHJ9zDJOMdmiav1oM='),
    ('cr.ktnq', 'Phòng Kế toán và Ngân quỹ - Chi nhánh Cam Ranh Khánh Hòa (tài khoản lập hồ sơ)', 'CR-KTNQ', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$bQcVeinsnFqcgGUI8r3SLQ$gszu5C80bmp3u1PFVPgrcPHRx27iLPDQa1TsH4D950M='),
    ('cr.kh', 'Phòng Khách hàng - Chi nhánh Cam Ranh Khánh Hòa (tài khoản lập hồ sơ)', 'CR-KH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$3wDo0YPSBqTbZvDlJJIaRA$BjNK7UIMxkH68oaSOO2+HgURkFEXP0nIDVO4WqhiSEs='),
    ('cr.th', 'Phòng Tổng hợp - Chi nhánh Cam Ranh Khánh Hòa (tài khoản lập hồ sơ)', 'CR-TH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$Fda24BR5fVx4kPMywKSSiZ$Hkx8vCUHRRXD4F4urUiYrgHbThcsjOCknN/mRxHGMqc='),
    ('cr.luutru', 'Cán bộ lưu trữ - Chi nhánh Cam Ranh Khánh Hòa', 'CR', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$uZ2kh6N3xHu7fan30Mns5i$loK6VQSAAO/d6oHacpR69YVRncRsNqSEkBjFVzFNC8U='),
    ('cr.kiemsoat', 'Kiểm soát lưu trữ - Chi nhánh Cam Ranh Khánh Hòa', 'CR', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$KH5QwxOvG3zyBnhgwUGR0w$PPrStBBhXTJgKlxJTxN47suZsO4HCXAB42h9Y901vvA='),
    ('cr.lanhdao', 'Lãnh đạo - Chi nhánh Cam Ranh Khánh Hòa', 'CR', 'LANH_DAO_LUU_TRU', 'pbkdf2_sha256$1000000$SXeux8fcgdZ4XG2kCpIwzO$TSsI+pImZXl4ZwNYsbhE8s8dWmEoGEHplLXXmW70Iow='),
    ('dk.kh', 'Phòng Khách hàng - Chi nhánh Diên Khánh Khánh Hòa (tài khoản lập hồ sơ)', 'DK-KH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$4prcPw2WDTWjVY2chQtunp$VUBBCbErhnDc/tn40EAhDs3kT8rLXZMYL/2J2WERN/Y='),
    ('dk.ktnq', 'Phòng Kế toán và Ngân quỹ - Chi nhánh Diên Khánh Khánh Hòa (tài khoản lập hồ sơ)', 'DK-KTNQ', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$VKi8iqnMq7IwqF8PQIkJ4T$Im4pkaDH2ZvtFQHjdGAK0fCR0AALGZMDM3yg7ILUbKM='),
    ('dk.th', 'Phòng Tổng hợp - Chi nhánh Diên Khánh Khánh Hòa (tài khoản lập hồ sơ)', 'DK-TH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$D3PuZ6KXgMidLUWhnNvPiL$uYwt19nUq0WGilLwCg5qZTDhal63uYT+fsXHY8SynoU='),
    ('dk.luutru', 'Cán bộ lưu trữ - Chi nhánh Diên Khánh Khánh Hòa', 'DK', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$wdydcTiAWk2phxupD3rtmm$WlMBBhzM+GQ1IiQBX6ZxeAceoHMbnleHtjmvg9B9EM8='),
    ('dk.kiemsoat', 'Kiểm soát lưu trữ - Chi nhánh Diên Khánh Khánh Hòa', 'DK', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$bWqtP2mPXZ0gBTFL8izaLl$BvhFoe+RhgI+geDhILoWgok2dKjK+q9+c8sVJmGhlwA='),
    ('dk.lanhdao', 'Lãnh đạo - Chi nhánh Diên Khánh Khánh Hòa', 'DK', 'LANH_DAO_LUU_TRU', 'pbkdf2_sha256$1000000$ygRL2t0v1cUNFGfbKqzEH4$OwRD3iEOjwpmGIM41HB2s0azFhDkdXxxiRGekTNrP8M='),
    ('nh.kh', 'Phòng Khách hàng - Chi nhánh Ninh Hòa Khánh Hòa (tài khoản lập hồ sơ)', 'NH-KH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$HNWsYvuj7zvNaDQRZLGRt8$oMyusQyHCN/40x+4fTDojiSO+qMREEnLXtBgSLqy6Qk='),
    ('nh.ktnq', 'Phòng Kế toán và Ngân quỹ - Chi nhánh Ninh Hòa Khánh Hòa (tài khoản lập hồ sơ)', 'NH-KTNQ', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$VhWVMEVgR5sX2VsPYWnYCD$WIppA1oiY4iBnckFcXH3qoz9Qb0kFklGgMMRJ40v5kU='),
    ('nh.th', 'Phòng Tổng hợp - Chi nhánh Ninh Hòa Khánh Hòa (tài khoản lập hồ sơ)', 'NH-TH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$CbWGOStcgOH5qY25k6zTHE$Cr0EdXtEGJ4TEwZP6io2BW+a8sg3+i8DG7OrC6BFEPs='),
    ('nh.luutru', 'Cán bộ lưu trữ - Chi nhánh Ninh Hòa Khánh Hòa', 'NH', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$fy3CKCkQ5vqPbpZLuT80WU$7GZg9MSF6Lh1zSOUVELZkJD70GM9/CuKCzTAF5ALLsU='),
    ('nh.kiemsoat', 'Kiểm soát lưu trữ - Chi nhánh Ninh Hòa Khánh Hòa', 'NH', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$0V7jNceHr74Gdx4q0XE6yq$UxGWxqO1fqP3oVzOlbyuGlOPjJzC2d7iJz3qetHkyd4='),
    ('nh.lanhdao', 'Lãnh đạo - Chi nhánh Ninh Hòa Khánh Hòa', 'NH', 'LANH_DAO_LUU_TRU', 'pbkdf2_sha256$1000000$FLonAyLOsdnOwsroB7NnnQ$gX5415CbUm2qvHdI8ztOqfEo1qsJH3jdDQqE4LI51Bo='),
    ('vn.ktnq', 'Phòng Kế toán và Ngân quỹ - Chi nhánh Vạn Ninh Khánh Hòa (tài khoản lập hồ sơ)', 'VN-KTNQ', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$qNxIethJN8NOEyAwGE7M9m$V5r/FXYJlSRjPXNuWDkjCIC+bqxwshsDLaMsfOVwanQ='),
    ('vn.kh', 'Phòng Khách hàng - Chi nhánh Vạn Ninh Khánh Hòa (tài khoản lập hồ sơ)', 'VN-KH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$svkMyrzgdNJPHbutAT9e8M$r/0imHODidTDISShHtZvcqBuZ8t2nfL4uuP0lsSua7Q='),
    ('vn.th', 'Phòng Tổng hợp - Chi nhánh Vạn Ninh Khánh Hòa (tài khoản lập hồ sơ)', 'VN-TH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$f1nsg989pLT9DjDSswyhV4$wlE1ZZ0Z8AWX39gt6+DZGvkPhvYdL8O9jJ6RFB2bUD4='),
    ('vn.luutru', 'Cán bộ lưu trữ - Chi nhánh Vạn Ninh Khánh Hòa', 'VN', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$il3fcZx47xXRXq8BSeYU3i$FOZKz9FTSE+6Y88/WWU6wbc+J6N/Mm31Jc/raxSZd6I='),
    ('vn.kiemsoat', 'Kiểm soát lưu trữ - Chi nhánh Vạn Ninh Khánh Hòa', 'VN', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$4fYW0NXW14h6J7XJj8o3Hv$21+rFbleK/5LKXuS5ekeHfv1cnpVlVmUmNz5mAlO1lw='),
    ('vn.lanhdao', 'Lãnh đạo - Chi nhánh Vạn Ninh Khánh Hòa', 'VN', 'LANH_DAO_LUU_TRU', 'pbkdf2_sha256$1000000$DgVK4o9WSsaR5K3b0HSPu9$WG2Om+gcZK5Ltjd95p8Ru/Z22E0g3QxFOWNDauHI60U='),
    ('cl.ktnq', 'Phòng Kế toán và Ngân quỹ - Chi nhánh Cam Lâm Khánh Hòa (tài khoản lập hồ sơ)', 'CL-KTNQ', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$VDZ4HL2KrZwkVG64AqnARm$A3s32c5wMYiyMaUfPJtq4AFikPrHUAiiBkiy07vbKVw='),
    ('cl.kh', 'Phòng Khách hàng - Chi nhánh Cam Lâm Khánh Hòa (tài khoản lập hồ sơ)', 'CL-KH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$a6jlWpFpAWt4aPPLWJdjcN$n7p3QVmYMjYUPuvZ+RtGqA4Ydqx/lGDI4oWaSuggRFU='),
    ('cl.luutru', 'Cán bộ lưu trữ - Chi nhánh Cam Lâm Khánh Hòa', 'CL', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$UFt3FOib326SLgc6u6H5iK$qLK22ng99y+OZJin9AZkNQse+pNifYhROXn9euB4Okw='),
    ('cl.kiemsoat', 'Kiểm soát lưu trữ - Chi nhánh Cam Lâm Khánh Hòa', 'CL', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$fdUn7l1YIMTF7uZiDksusz$On2ckVrH8/dh0KHSTvyyuv5DPaCUXkZ99G+4unZvrn8='),
    ('cl.lanhdao', 'Lãnh đạo - Chi nhánh Cam Lâm Khánh Hòa', 'CL', 'LANH_DAO_LUU_TRU', 'pbkdf2_sha256$1000000$rNmj7oBbkFw2WZyKueNyJp$T0ITp82WgRCvfXbA57JPMPvOXyoToI0yDtX//yd46pM='),
    ('bnt.ktnq', 'Phòng Kế toán và Ngân quỹ - Chi nhánh Bắc Nha Trang Khánh Hòa (tài khoản lập hồ sơ)', 'BNT-KTNQ', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$eiBigyrdFXlkUDXwmY3d4X$ox2cD/EJW2R5WCCaa5XNxBMVtKiklZiExtGlSq3fj5E='),
    ('bnt.kh', 'Phòng Khách hàng - Chi nhánh Bắc Nha Trang Khánh Hòa (tài khoản lập hồ sơ)', 'BNT-KH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$YE6FDoIJ1q0Mvqk97M0qES$x9rPyZhgjHByhUbH0fg11XYl3bHjgHibUWtocvzztvo='),
    ('bnt.luutru', 'Cán bộ lưu trữ - Chi nhánh Bắc Nha Trang Khánh Hòa', 'BNT', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$x6H3jt0eyoJDfXr5iATMfu$HoEAPe/Sbq+EKAF0kHFriFtbHyFWSQF7GdgBu5GVgMs='),
    ('bnt.kiemsoat', 'Kiểm soát lưu trữ - Chi nhánh Bắc Nha Trang Khánh Hòa', 'BNT', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$GLKLbME1hhkZIG7bvgtPne$GVyNNAb/11wPL8PoskQ34Cn17HkJd8eW76fgco3w0VM='),
    ('bnt.lanhdao', 'Lãnh đạo - Chi nhánh Bắc Nha Trang Khánh Hòa', 'BNT', 'LANH_DAO_LUU_TRU', 'pbkdf2_sha256$1000000$TW6OrPP79wgEP8ASsaJiyW$sVKsQBYSXuDXEndMRvEhljHEHZnSGeOKM485BuKA3Kc='),
    ('nnt.ktnq', 'Phòng Kế toán và Ngân quỹ - Chi nhánh Nam Nha Trang Khánh Hòa (tài khoản lập hồ sơ)', 'NNT-KTNQ', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$64IkVNXMEX3m7j87cFTFKe$/zFSoRZXfC6u+IFNwmjqMTxMia2n3sfEecJ5nTuADig='),
    ('nnt.kh', 'Phòng Khách hàng - Chi nhánh Nam Nha Trang Khánh Hòa (tài khoản lập hồ sơ)', 'NNT-KH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$6pFmcvq34keeeLDaU8ACks$BFeVjhO0xH5o/Byw2kcRwWqJTg5dlMhFlfq5F+JmXlk='),
    ('nnt.luutru', 'Cán bộ lưu trữ - Chi nhánh Nam Nha Trang Khánh Hòa', 'NNT', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$Ybqq3K13qkku8aITCc1w4u$3Ymyg80otsx6vrXnP6OiGeiZNq9nDnm+ak7o5UqizyI='),
    ('nnt.kiemsoat', 'Kiểm soát lưu trữ - Chi nhánh Nam Nha Trang Khánh Hòa', 'NNT', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$egTTDa4sOIdEupGuUZ0jTl$zq8409p7kcg+dCLd/ObFpQhnTxpqpuYQfHDA9x/h0PE='),
    ('nnt.lanhdao', 'Lãnh đạo - Chi nhánh Nam Nha Trang Khánh Hòa', 'NNT', 'LANH_DAO_LUU_TRU', 'pbkdf2_sha256$1000000$7961j8PEBoYiSw3VBZn0bV$fXcR2akzuTUlDIaMR3BxUDIc9tG3GDSWsGFEuTUnVgg='),
    ('ks.ktnq', 'Phòng Kế toán và Ngân quỹ - Chi nhánh Khánh Sơn Khánh Hòa (tài khoản lập hồ sơ)', 'KS-KTNQ', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$ZGe2g95VocJPeCPHFYtkEV$hyio3NugtPT4qPCL+QYMh0geEbJW0s56E/sF7+XPduE='),
    ('ks.kh', 'Phòng Khách hàng - Chi nhánh Khánh Sơn Khánh Hòa (tài khoản lập hồ sơ)', 'KS-KH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$hIuCgVHmbZiqHdInr5wfHf$3lnh1vDoM1MP4qS4KJjF5qotMh/EFQz+tgMuviocSgs='),
    ('ks.luutru', 'Cán bộ lưu trữ - Chi nhánh Khánh Sơn Khánh Hòa', 'KS', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$VY0kgZUZaoH5qca9vK6hiy$YtH1hk7Z6KafX+5FPeDI9N1SJAfzfysP8PkU03HvkcE='),
    ('ks.kiemsoat', 'Kiểm soát lưu trữ - Chi nhánh Khánh Sơn Khánh Hòa', 'KS', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$ma7MHZkpnk3u90tluN7Xa0$fwyGVPHZZvqhtYXEplV+aTM8uWkSsLLGR3D0+GNIPBw='),
    ('ks.lanhdao', 'Lãnh đạo - Chi nhánh Khánh Sơn Khánh Hòa', 'KS', 'LANH_DAO_LUU_TRU', 'pbkdf2_sha256$1000000$H9GLU5i5n8AzmmsZyl7Q0q$uvIaeQNmXhkG2BHgzymdKascqFHkBRdEKJQCq2wHnGw='),
    ('kv.ktnq', 'Phòng Kế toán và Ngân quỹ - Chi nhánh Khánh Vĩnh Khánh Hòa (tài khoản lập hồ sơ)', 'KV-KTNQ', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$pVa1dtaMOYqE1SaIJ7AXlG$N/8a9M48g/aa0GzklCpGOGafkubJ3is7pjFdjhgV+hk='),
    ('kv.kh', 'Phòng Khách hàng - Chi nhánh Khánh Vĩnh Khánh Hòa (tài khoản lập hồ sơ)', 'KV-KH', 'CAN_BO_LAP_HO_SO', 'pbkdf2_sha256$1000000$BjbaAGX7Bm5L4YNzCyNrZB$I8n719G6jJ8bqrFz54wP/M3j9kPPZphfIQMVggquSIo='),
    ('kv.luutru', 'Cán bộ lưu trữ - Chi nhánh Khánh Vĩnh Khánh Hòa', 'KV', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$YNvxcez2WLC8XAt6yhNGUp$iCqJkUuiduZyr/8VaqFHxqsP8uB8exDrx+FoyuO+1CU='),
    ('kv.kiemsoat', 'Kiểm soát lưu trữ - Chi nhánh Khánh Vĩnh Khánh Hòa', 'KV', 'CAN_BO_LUU_TRU', 'pbkdf2_sha256$1000000$rowk4UgG748niN1n99BsOp$YOzpMqLCvefUIty2Ol3IXZ3HfNZAKsQsv7QiOivkSE8='),
    ('kv.lanhdao', 'Lãnh đạo - Chi nhánh Khánh Vĩnh Khánh Hòa', 'KV', 'LANH_DAO_LUU_TRU', 'pbkdf2_sha256$1000000$EW1wMtcUOAZ6lm49RHnV6C$xY4181tt/mmPbPg1dzJWASH2c3WCHAD8lXUQ1GD2mng='),
]


def tao(apps, schema_editor):
    DonVi = apps.get_model("to_chuc", "DonVi")
    NguoiDung = apps.get_model("tai_khoan", "NguoiDung")
    VaiTro = apps.get_model("tai_khoan", "VaiTro")
    PhanCong = apps.get_model("tai_khoan", "PhanCong")
    if not DonVi.objects.filter(ma="4700").exists():
        return
    hom_nay = datetime.date(2026, 12, 8)
    for ten_dn, ho_ten, ma_dv, ma_vt, bam in TAI_KHOAN:
        dv = DonVi.objects.filter(ma=ma_dv).first()
        if dv is None or NguoiDung.objects.filter(username__iexact=ten_dn).exists():
            continue
        nd = NguoiDung.objects.create(username=ten_dn, ho_ten=ho_ten, don_vi=dv, password=bam,
                                      bat_buoc_doi_mat_khau=True, is_active=True)
        PhanCong.objects.create(nguoi_dung=nd, vai_tro=VaiTro.objects.get(ma=ma_vt), don_vi_pham_vi=dv,
                                bao_gom_don_vi_con=True, tu_ngay=hom_nay, van_ban_phan_cong=VAN_BAN)


class Migration(migrations.Migration):
    dependencies = [("tai_khoan", "0012_quyen_de_xuat_xoa_ho_so"), ("to_chuc", "0002_co_cau_agribank_khanh_hoa")]
    operations = [migrations.RunPython(tao, migrations.RunPython.noop)]
