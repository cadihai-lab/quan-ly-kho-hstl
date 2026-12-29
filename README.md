# Quản lý kho lưu trữ hồ sơ tài liệu (Kho HSTL)

Ứng dụng web quản lý kho lưu trữ hồ sơ giấy và tài liệu điện tử cho Agribank Chi nhánh Khánh Hòa.
Giao diện co giãn, dùng được trên máy tính và điện thoại.

Căn cứ nghiệp vụ: QT 2719/QTr-NHNo-VP, QĐ 424/QyĐ-HĐTV-VP và QĐ 1876/QĐ-NHNo.KH-TH (Danh mục hồ sơ,
tài liệu lưu trữ của chi nhánh). Hệ thống **không** tự đặt thời hạn bảo quản hay quy trình: danh mục và thời
hạn được nhập theo quyết định của Giám đốc, có người khác đối chiếu rồi mới khóa.

## Trạng thái

| Giai đoạn | Nội dung | Trạng thái |
|---|---|---|
| 1. Nền tảng | Đăng nhập, đơn vị, vai trò, phân quyền theo phạm vi, nhật ký hệ thống, sao lưu | Đã gộp |
| 2. Danh mục và kho | Danh mục hồ sơ và thời hạn bảo quản (phiên bản, ghi nhận ban hành), cây vị trí kho, sức chứa, hộp/cặp, nhãn M08 có QR | Đã gộp |
| 3. Hồ sơ và nhập kho | Phông, hồ sơ, đợt nộp lưu (M04, M05), tiếp nhận và đánh số, bàn giao nhập kho (M06, M07), sổ M10, nhập sổ quản lý hồ sơ cũ | Đã gộp |
| 4. Tra cứu và khai thác | Tra cứu không dấu, nhiều bộ lọc; phiếu yêu cầu M13, kiểm tra, duyệt, giao nhận M14, sổ M12, biên bản M15, bản sao | Đã gộp |
| 5. Thời hạn và hủy | Danh sách hồ sơ hết thời hạn; đợt xét hủy: danh mục M16, thuyết minh M17, Hội đồng và biên bản M18, thẩm định, quyết định M19, bàn giao M20, biên bản hủy M21 | Đã gộp |
| 6. Kiểm kê, điều chuyển | Kiểm kê kho theo hộp (quét QR), thiếu/thừa/hư hỏng, biên bản; điều chuyển hồ sơ sang đơn vị khác, sang hộp ở kho khác, ra kho/chi nhánh khác | Đã gộp |
| 7. Báo cáo | Thống kê chung theo đơn vị, năm, kho và hoạt động trong kỳ, xuất Excel; hướng dẫn vận hành (`docs/HUONG_DAN_VAN_HANH.md`) | **Đang xem xét** |
| Mở rộng | Số hóa (tạm hoãn đến khi có hạ tầng; bản nháp chưa kiểm thử ở nhánh `mo-rong-so-hoa`) | Hoãn |

## Công nghệ

Python 3.12+ · Django 5.2 LTS · PostgreSQL 14+ · Bootstrap 5.3 (đóng gói sẵn trong `static/vendor`, không cần Internet).

## Cấu trúc

```
config/            cấu hình Django
apps/to_chuc/      đơn vị (cây chi nhánh, phòng, PGD, tổ)
apps/tai_khoan/    người dùng, vai trò, quyền, phân công; đăng nhập, khóa tạm
apps/nhat_ky/      nhật ký hệ thống chỉ ghi thêm, có chuỗi băm
apps/danh_muc/     danh mục hồ sơ và thời hạn bảo quản theo quyết định của Giám đốc
apps/kho/          kho, phòng, giá, kệ, ngăn; hộp/cặp; di chuyển; nhãn M08
apps/ho_so/        phông, hồ sơ, đợt nộp lưu, đợt nhập kho, nhập sổ cũ (so_cu.py), tra cứu
apps/khai_thac/    phiếu yêu cầu sử dụng tài liệu, giao nhận, sổ M12, biên bản hư hỏng/mất
apps/xet_huy/      hồ sơ hết thời hạn, đợt xét hủy (M16–M21), hồ sơ về việc hủy
apps/kiem_ke/      đợt kiểm kê kho, kết quả từng hộp, biên bản
apps/dieu_chuyen/  điều chuyển hồ sơ (sang đơn vị, hộp ở kho khác, ra ngoài chi nhánh)
apps/bao_cao/      thống kê chung, xuất Excel (chỉ đọc)
du_lieu/           danh_muc_qd1876.csv (chép từ bản quét QĐ 1876, cần đối chiếu)
templates/ static/ giao diện
scripts/           sao_luu.sh, phuc_hoi.sh (Linux); sao_luu.ps1, phuc_hoi.ps1 (Windows); chay_ung_dung.py (Waitress)
deploy/windows/    Caddyfile (cổng HTTPS trên Windows)
docs/              hướng dẫn cài đặt, vận hành, sao lưu, phục hồi
kiem_ke_online/    chương trình RIÊNG kiểm kê bằng điện thoại, xem docs/KIEM_KE_DIEN_THOAI.md
tests/             kiểm thử tự động
```

## Cài đặt (máy phát triển)

Hướng dẫn cài đặt máy chủ, vận hành theo vai trò, việc định kỳ, sao lưu, phục hồi và sự cố thường gặp:
[docs/HUONG_DAN_VAN_HANH.md](docs/HUONG_DAN_VAN_HANH.md).

```bash
python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # sửa DJANGO_SECRET_KEY, DB_PASSWORD...; đặt DJANGO_DEBUG=1 khi phát triển

# Tạo CSDL (chạy bằng tài khoản quản trị PostgreSQL)
sudo -u postgres psql -c "CREATE ROLE kho_hstl_app LOGIN PASSWORD 'doi-mat-khau' CREATEDB"
sudo -u postgres createdb -O kho_hstl_app kho_hstl

python manage.py migrate
python manage.py tao_quan_tri --ten-dang-nhap quantri --ho-ten "Quản trị hệ thống" \
    --ma-don-vi CN-KH --ten-don-vi "Agribank Chi nhánh Khánh Hòa"
python manage.py runserver
```

`python manage.py tao_du_lieu_thu` tạo đơn vị và tài khoản **giả** để thử (chỉ chạy khi DEBUG=1).
Không dùng dữ liệu khách hàng thật để thử nghiệm.

## Phân quyền

- Quyền = **vai trò × phạm vi đơn vị × thời hạn** (bảng Phân công). Phạm vi trống nghĩa là toàn chi nhánh.
- Cờ `is_superuser` của Django **không** mang quyền nghiệp vụ. Không có trang Django admin.
- Không ai tự giao hay tự kết thúc vai trò của chính mình; không tự khóa tài khoản của mình.
- Quản trị hệ thống, Lãnh đạo đơn vị lưu trữ và Kiểm tra kiểm soát được xem nhật ký (chi nhánh xác nhận
  02/12/2026).
- Không xóa đơn vị, người dùng, vai trò, phân công: chỉ ngừng hoạt động, khóa, hoặc kết thúc.
- Đăng nhập sai 5 lần thì tạm khóa 15 phút; phiên hết hạn sau 30 phút không thao tác; tài khoản mới và
  mật khẩu do quản trị đặt lại phải đổi ở lần đăng nhập kế tiếp (các số này chỉnh trong `.env`).

## Danh mục hồ sơ và thời hạn bảo quản

Mỗi quyết định ban hành danh mục là một **phiên bản**:

1. Cán bộ lưu trữ tạo bản nháp (số, ngày quyết định, người ký, ngày hiệu lực, danh mục bị thay thế, bản quét PDF).
2. Nhập tệp `.xlsx` hoặc `.csv` (cột `stt, ma, nhom, ten, thoi_han, ghi_chu`). Kiểm tra hết tệp, có một lỗi thì
   không nhập dòng nào; nhập lại sẽ thay toàn bộ bản nháp.
3. Người **khác** người nhập liệu (Lãnh đạo đơn vị lưu trữ hoặc Người có thẩm quyền) đối chiếu với bản giấy rồi
   bấm "Ghi nhận ban hành". Danh mục bị khóa ở cả ứng dụng và CSDL (trigger); danh mục bị thay thế chuyển sang
   "Hết hiệu lực" nhưng vẫn giữ nguyên để hồ sơ đã gắn giữ thời hạn cũ.

Thời hạn được nhận dạng: "Vĩnh viễn", "N năm" (từ 2 đến 70 năm theo QĐ 424 Điều 9). Ghi khác được giữ nguyên văn và
đánh dấu "xem xét riêng"; QĐ 1876 có 2 dòng như vậy: 101 ("Đến khi văn bản hết hiệu lực thi hành") và 1513
("Lưu trữ dữ liệu giám sát tối thiểu 90 ngày").

`du_lieu/danh_muc_qd1876.csv`: 256 dòng, 23 nhóm, chép tay từ bản quét QĐ 1876 ngày 20/7/2026. **Phải đối chiếu
với bản giấy trước khi ghi nhận ban hành.** Lưu ý dòng 211 trong quyết định ghi số ký hiệu "2016" (nằm giữa 2105 và
2106), đã giữ đúng như văn bản.

## Kho, hộp và nhãn

- Cây vị trí: Kho › Phòng › Giá › Kệ › Ngăn. Kho là cấp gốc, có đơn vị quản lý (để phân phạm vi) và tên phông.
- Mã vị trí và số hộp do người dùng nhập (chi nhánh chưa có quy ước); hệ thống chặn trùng, không phân biệt hoa thường.
- Sức chứa tính theo **số hộp**, đặt ở cấp bất kỳ; khi thêm hoặc chuyển hộp, hệ thống kiểm tra cấp đó và mọi cấp
  trên. (Mét giá có thể bổ sung sau nếu cần.)
- Đổi vị trí hộp chỉ qua chức năng Di chuyển (bắt buộc lý do); lịch sử di chuyển chỉ ghi thêm, chặn sửa xóa ở CSDL.
- Không xóa vị trí, hộp: chỉ ngừng sử dụng. Không ngừng được vị trí đang còn hộp.
- Nhãn M08 (QT 2719): 120 × 90 mm gồm tên phông, tên kho, tên đơn vị, HỘP SỐ (hoặc CẶP SỐ), từ hồ sơ số, đến hồ sơ
  số; thêm mã QR chứa **chỉ số hộp**. Nhập hoặc quét số hộp vào ô tìm kiếm ở trang Hộp sẽ mở thẳng hộp đó.

## Hồ sơ, nộp lưu và nhập kho (QT 2719 Điều 5, 6, 11)

Luồng nộp lưu (phòng ban tự nhập, lưu trữ kiểm tra):
1. Cán bộ lập hồ sơ của đơn vị lập **đợt nộp lưu**, thêm từng hồ sơ hoặc nhập từ tệp (.xlsx/.csv). Mỗi hồ sơ phải
   chọn một loại trong danh mục **đang hiệu lực**; thời hạn bảo quản chép từ danh mục tại thời điểm lập, không nhập
   tay, danh mục đổi sau này không làm đổi thời hạn hồ sơ đã lập. Ký hiệu thông tin (mã hồ sơ) do người dùng nhập,
   hệ thống chặn trùng trong đơn vị.
2. Đơn vị bấm **Gửi lưu trữ**, in M04 (mục lục hồ sơ nộp lưu) và M05 (biên bản giao nhận) để ký.
3. Cán bộ lưu trữ **tiếp nhận** hoặc **trả lại** (bắt buộc ghi lý do). Khi tiếp nhận, chọn phông; hệ thống gợi ý
   số quản lý hồ sơ và hồ sơ số tiếp theo, đánh liên tục trong phông; sửa được, hệ thống chặn số trùng.
   Người lập hoặc người gửi đợt không được tự tiếp nhận.
4. Bản M04, M05 đã ký được quét thành PDF và tải lên đợt (đề xuất, chờ chi nhánh xác nhận).

Luồng nhập kho: cán bộ lưu trữ lập đợt bàn giao, chọn hồ sơ đã nộp lưu và người quản lý kho nhận; in M06 (bỏ qua
khi kiêm nhiệm) và M07. **Chỉ người quản lý kho được ghi trong đợt** mới xác nhận: với từng hồ sơ gõ/quét số hộp, cặp
hoặc bìa, hoặc mã tầng kệ nếu để rời nguyên cục trên tầng (chi nhánh xác nhận 03/12/2026); hồ sơ chuyển sang "Trong
kho", nhãn M08 của hộp/cặp/bìa tự cập nhật từ/đến hồ sơ số, sổ M10 tự ghi. Mỗi hồ sơ trong kho có đúng một nơi đặt
(CSDL ràng buộc). Hồ sơ để rời chỉ đặt ở vị trí cấp thấp nhất (tầng kệ), không tính vào sức chứa (sức chứa đếm theo
hộp). Đổi nơi đặt trong cùng kho (bỏ vào hộp/cặp/bìa khác, lấy ra để rời) làm ở trang hồ sơ, bắt buộc ghi lý do, ghi
nhật ký; sang kho khác vẫn qua đợt điều chuyển. Kiểm kê coi mỗi tầng có hồ sơ để rời là một đơn vị kiểm như một hộp.

Không xóa hồ sơ, phông, đợt (ứng dụng chặn và trigger CSDL chặn). Dòng nhập nhầm trong đợt chưa gửi được đánh dấu
"Đã hủy nháp", vẫn giữ lại.

Bản in M04–M07 bố trí theo các cột của mẫu trong QT 2719; phần chữ của biên bản để chấm cho người ký ghi tay.
Cần đối chiếu với mẫu giấy trước khi dùng chính thức.

### Nhập sổ quản lý hồ sơ cũ

Trang Hồ sơ › Nhập sổ cũ (quyền `ho_so.nhap_du_lieu_cu`). Đọc tệp .xlsx theo bố cục sổ của chi nhánh: tìm dòng
tiêu đề cột trên từng trang tính (STT, Ngày tháng nhập, Tài liệu của đơn vị, Hộp/cặp số, Hồ sơ số, Tiêu đề, Ngày
tháng BĐ - KT, Thời hạn, Ngày công việc kết thúc, Số tờ, Giá số, Ghi chú). Cách viết tiêu đề khác thì thêm vào
`HO_SO_COT_SO_CU` trong settings, không cần sửa mã.

- Bước xem trước: chọn trang tính, chọn đơn vị trong hệ thống cho từng tên đơn vị ghi trong sổ (hệ thống gợi ý khi
  khớp mã hoặc tên; có thể "Bỏ qua"), xem thống kê điểm cần rà soát. Chưa ghi gì cho tới khi bấm Nhập.
- Giữ nguyên văn: thời gian, ngày kết thúc, hộp, hồ sơ số, giá, ghi chú; ghi nguồn "tệp · trang tính · dòng · STT".
- Chỉ chuyển đổi cách viết rõ ràng: "30 năm", "05 năm", "15.năm", "Vĩnh viễn"; ngày dạng dd/mm/yyyy, mm/yyyy,
  T1/2023, khoảng "01/01 - 30/01/1996", "11/9/2019 đến 14/5/2020", số sê-ri ngày của Excel.
- Không đoán: thiếu thời hạn, thời hạn không đọc được, hai cột năm kết thúc mâu thuẫn (để trống năm kết thúc),
  số tờ có ký tự lạ, ô lỗi công thức… vẫn nhập nhưng gắn **cần rà soát** với lý do. Lọc "Cần rà soát" ở trang Hồ sơ,
  sửa thời hạn theo bìa hồ sơ thật và xóa ghi chú rà soát khi xong (mọi lần sửa đều ghi nhật ký).
- Hồ sơ sổ cũ vào trạng thái "Đã nộp lưu, chưa vào kho", chưa có phông/hồ sơ số; xếp hộp qua chức năng Nhập kho.
- Chặn nhập lại cùng một tệp (so mã băm SHA-256). Tệp tạm ở `media/nhap_tam/` (không phục vụ qua web) bị xóa ngay
  sau khi nhập hoặc hủy.

## Tra cứu và khai thác (QT 2719 Điều 12; QĐ 424 Điều 14, 15)

**Tra cứu** (trang Hồ sơ): gõ có dấu hoặc không dấu ("bao cao" ra "Báo cáo"), nhiều từ thì phải có đủ các từ; lọc
theo đơn vị (chỉ trong phạm vi được xem), năm kết thúc, thời hạn, số ký hiệu danh mục, số hộp, phông, hình thức,
nguồn, trạng thái, cần rà soát. Mọi người dùng xem được thông tin hồ sơ của phòng mình (theo đơn vị của tài
khoản) mà không cần phiếu; xem phòng khác cần quyền theo phân công.

**Khai thác** (trang Khai thác):
1. **Ai cũng lập được phiếu** (người dùng có tài khoản gắn đơn vị). Người sử dụng lập **phiếu yêu cầu (M13)**: hình thức (đọc tại chỗ, mang ra khỏi phòng/kho, cấp bản sao, bản sao
   có xác thực), mục đích, hồ sơ yêu cầu, số lượng, thời gian sử dụng đến ngày (bắt buộc với đọc tại chỗ và mang
   ra). Trước khi gửi phải đánh dấu **"Văn bản/Tờ trình đề nghị đã được lãnh đạo duyệt"**; tải bản quét là
   không bắt buộc. Họ tên, đơn vị lấy
   theo tài khoản. Cán bộ lưu trữ, người quản lý kho được lập thay, kể cả cho người ngoài Agribank (phải ghi cơ
   quan, số giấy giới thiệu/công văn, loại và số giấy tờ tùy thân; không lưu ảnh giấy tờ tùy thân).
2. **Người quản lý kho kiểm tra**: đạt thì trình duyệt; không đạt thì trả lại người lập, bắt buộc ghi lý do.
3. **Lãnh đạo lưu trữ hiện hành duyệt** hoặc không duyệt (bắt buộc lý do). Ủy quyền: phân công vai trò Lãnh đạo lưu
   trữ có thời hạn cho người được ủy quyền. Người lập, người sử dụng, người kiểm tra không tự duyệt.
4. **Giao**: người quản lý kho tra tìm, chọn hồ sơ thực giao (phải đang trong kho, không đang được dùng theo phiếu
   khác), ghi số lượng; bản sao có xác thực phải ghi người ký. Hệ thống ghi **sổ M12**, in **M14**.
   Bản sao xong ngay; đọc tại chỗ và mang ra thì hồ sơ hiện "đang được sử dụng".
5. **Nhận lại**: bắt buộc xác nhận đã kiểm tra từng tờ, ghi người trả và tình trạng; in phần hoàn trả của M14.
   Hư hỏng/mất: lập **biên bản M15**, in, xin ý kiến Lãnh đạo lưu trữ.
6. **Quá hạn trả**: danh sách "Quá hạn trả" để người quản lý kho báo cáo Lãnh đạo (hệ thống không tự đặt hạn).

**Không có tài khoản**: chỉ **lập phiếu** tại `/tra-cuu/lap-phieu/` (liên kết ở trang đăng nhập), tự ghi tài liệu cần
dùng, **chỉ từ máy trong mạng nội bộ** (`MANG_NOI_BO`, mặc định các dải địa chỉ riêng 10/8, 172.16/12, 192.168/16 và
127/8). **Không tra cứu được hồ sơ** (chi nhánh yêu cầu 29/12/2026, thay quyết định 04/12/2026): `/tra-cuu/` phải đăng
nhập (và cũng chỉ mở trong mạng nội bộ), tìm trong toàn chi nhánh, tối đa `TRA_CUU_CONG_KHAI_TOI_DA` (100) kết quả, chỉ hiện mã, tiêu đề, đơn vị, năm, thời
hạn (không hiện nơi đặt, ghi chú, nội dung sổ cũ). Phiếu tự khai họ tên, chức vụ, đơn vị, số điện
thoại, không tải tệp; vào thẳng bước người quản lý kho kiểm tra, mang nhãn "không đăng nhập"; kiểm tra không đạt thì
phiếu kết thúc (không trả lại vì không ai sửa được). Mỗi máy tối đa `PHIEU_KHONG_DANG_NHAP_MOI_GIO` (3) phiếu/giờ;
nhật ký ghi địa chỉ máy. Người quản lý kho đối chiếu người thật khi giao (ký M14). Người ngoài Agribank vẫn do cán bộ
lưu trữ lập thay.

Các bản M13, M14, M15 in ra để ký tay, quét PDF tải lên phiếu. Không xóa phiếu, sổ giao nhận, biên bản (ứng dụng và
trigger CSDL); phiếu chưa kiểm tra chỉ được người lập hủy. Mọi bước đều ghi nhật ký hệ thống.

## Thời hạn bảo quản và xét hủy (QT 2719 Điều 13; QĐ 424 Điều 9, 17, 18)

**Hồ sơ hết thời hạn** (trang Xét hủy → Hồ sơ hết thời hạn): thời hạn tính theo năm, kể từ năm kết thúc công việc
(QĐ 424 Đ9 k3). Hồ sơ kết thúc năm Y, thời hạn N năm được đưa vào danh sách từ năm Y + N + 1 (chi nhánh xác nhận
02/12/2026; đổi bằng biến môi trường `HO_SO_HET_HAN_CONG_THEM_NAM`, mặc định 1). Chỉ tính hồ sơ đang ở lưu trữ
(đã nộp lưu hoặc trong kho). Hồ sơ vĩnh viễn không bao giờ vào danh sách và không thêm được vào danh mục hủy. Hệ
thống tách riêng ba nhóm không tự xác định được: thời hạn ghi dạng chữ, chưa rõ năm kết thúc (sổ cũ), đang cần rà
soát; lưu trữ xem xét và thêm tay, bắt buộc giải trình.

**Đợt xét hủy** (một đợt là một "hồ sơ về việc hủy", không xóa được, lưu ít nhất 20 năm kể từ ngày hủy):
1. **Lập danh mục M16 và thuyết minh M17** (cán bộ lưu trữ): thêm hồ sơ hết hạn (chọn từ danh sách) hoặc thêm tay
   (trùng lặp, nhóm không tự xác định được; bắt buộc giải trình). Một hồ sơ chỉ nằm trong một đợt đang mở. In M16,
   M17, ký, tải bản quét rồi **trình**.
2. **Hội đồng** (tối thiểu 5 người, đúng 1 Chủ tịch, 1 Thư ký; ghi họ tên, chức vụ dạng chữ): ghi số quyết định
   thành lập, thời gian, địa điểm họp, ý kiến, tỷ lệ nhất trí; ghi ý kiến và **giữ lại** từng hồ sơ (giữ lại phải
   có lý do). In M18, ký, tải bản quét cùng quyết định thành lập Hội đồng rồi **ghi kết quả họp**. Trong thời gian
   này hồ sơ vẫn cho mượn; danh mục đã trình thì không sửa hồ sơ.
3. **Thẩm định**: chỉ khi đợt được đánh dấu "thuộc đối tượng nộp lưu lịch sử" (gửi Sở Nội vụ tỉnh): phải ghi số,
   ngày và tải văn bản thẩm định trước khi ghi quyết định.
4. **Quyết định hủy M19**: in dự thảo trình Giám đốc; số, ngày quyết định do người dùng nhập theo bản đã ký (hệ
   thống không cấp số), tải bản quét. Hồ sơ đang cho mượn phải nhận lại trước. Từ lúc này hồ sơ chuyển "đã có
   quyết định hủy, chờ tiêu hủy", không cho mượn, không dừng đợt được.
5. **Bàn giao M20** và **biên bản hủy M21** (cán bộ lưu trữ hoặc người quản lý kho): ghi ngày, các bên, nơi hủy,
   phương pháp, thành phần; tải bản quét. Hồ sơ chuyển "đã tiêu hủy", thông tin vẫn giữ. Đợt hiện cảnh báo nếu quá
   15 ngày kể từ ngày quyết định chưa hủy xong (`HUY_HAN_THUC_HIEN_NGAY`).

Đợt có thể **dừng** (bắt buộc lý do) trước khi có quyết định; hồ sơ trong đợt dừng được đưa vào đợt khác. Bản quét
tải lại thì giữ cả bản cũ. Không xóa đợt, dòng danh mục, thành viên, tệp (ứng dụng và trigger CSDL). Hủy dữ liệu
số (QĐ 424 Đ33–34) làm cùng phần số hóa (đã hoãn), vì hiện hệ thống chưa lưu tệp tài liệu điện tử.

Quyền mặc định (sửa được ở trang Vai trò): `xet_huy.lap` cho Cán bộ lưu trữ; `xet_huy.thuc_hien` (M20, M21) cho Cán
bộ lưu trữ và Quản lý kho; `xet_huy.xem` thêm cho Lãnh đạo lưu trữ và Kiểm tra kiểm soát.

## Kiểm kê kho (QĐ 424 Điều 10)

QT 2719 và QĐ 424 chỉ quy định kiểm tra định kỳ, đột xuất kho và hồ sơ, không có quy trình hay mẫu biên bản kiểm
kê. Cách làm dưới đây đã được chi nhánh xác nhận (02/12/2026); biên bản theo mẫu tự do, có thể chỉnh khi có mẫu riêng.

1. **Lập đợt** (người quản lý kho, cán bộ lưu trữ): chọn phạm vi (kho, phòng, giá…). Hệ thống chụp lại danh sách hộp
   đang sử dụng trong phạm vi và hồ sơ ghi trong từng hộp (trong kho hoặc chờ tiêu hủy); hồ sơ đang cho mượn được
   đánh dấu. Một hộp chỉ thuộc một đợt đang mở.
2. **Kiểm từng hộp**: quét QR nhãn hộp (hoặc gõ số hộp) để mở hộp; ghi từng hồ sơ có, hư hỏng (bắt buộc ghi tình
   trạng) hoặc thiếu; ghi hồ sơ thừa (tìm theo mã hoặc hồ sơ số, hoặc mô tả); ghi "không tìm thấy hộp", vị trí thực
   tế nếu hộp nằm sai chỗ, tình trạng hộp và nhãn.
3. **Kết thúc**: tất cả hộp phải đã kiểm; ghi thành phần, nhận xét, kiến nghị; in **biên bản kiểm kê** (mẫu tự do)
   gồm số liệu tổng hợp và chi tiết chênh lệch. Thiếu do đang cho mượn được tách riêng.

Kiểm kê **chỉ ghi nhận**: không tự sửa trạng thái, vị trí hồ sơ; chênh lệch được xử lý bằng các chức năng sẵn có
(di chuyển hộp, sửa hồ sơ) theo ý kiến lãnh đạo. Không xóa đợt và kết quả kiểm kê.

## Điều chuyển hồ sơ

Chi nhánh xác nhận (02/12/2026) ba trường hợp:

| Loại | Dùng khi | Khi Lãnh đạo lưu trữ xác nhận |
|---|---|---|
| (a) Chuyển hộp trong kho | đổi vị trí nguyên hộp | đã có ở trang Hộp → Di chuyển (giai đoạn 2) |
| (b) Sang đơn vị khác | kết thúc hoạt động, chia, tách, sáp nhập (QĐ 424 Điều 35–37) | hồ sơ đổi đơn vị; chặn nếu đơn vị nhận đã có hồ sơ cùng mã |
| (c1) Sang hộp ở kho khác | sắp xếp lại giữa các kho trong chi nhánh | hồ sơ đổi hộp; hộp đích phải đang sử dụng |
| (c2) Ra kho, chi nhánh khác | giao nơi khác quản lý | hồ sơ chuyển trạng thái "Đã chuyển ra kho, chi nhánh khác": vẫn tra cứu được, không cho mượn, không điều chuyển tiếp |

1. Cán bộ lưu trữ lập đợt: loại, trường hợp, căn cứ, nguồn (đơn vị hoặc hộp) và đích (đơn vị, hộp hoặc nơi nhận);
   chọn hồ sơ (hoặc thêm tất cả); gửi.
2. Lãnh đạo lưu trữ (khác người lập) xác nhận hoặc trả lại (bắt buộc lý do). Với (c1), (c2) hồ sơ đang cho mượn phải
   nhận lại trước. Đơn vị cũ, hộp cũ, trạng thái cũ ghi trên từng dòng và trong nhật ký.
3. In biên bản bàn giao (mẫu tự do, QĐ 424 không có mẫu), ký, tải bản quét.

Giả định chưa xác nhận: (c2) không ghi số lượng hồ sơ ra khỏi sức chứa kho vì sức chứa tính theo hộp; hộp rỗng sau khi
chuyển vẫn giữ đến khi quản lý kho đánh dấu ngừng sử dụng.

## Thống kê

Trang Thống kê (quyền `bao_cao.xem`: Cán bộ lưu trữ, Quản lý kho, Lãnh đạo lưu trữ, Kiểm tra kiểm soát) lấy số liệu
trực tiếp từ hệ thống, lọc theo kỳ (mặc định từ 01/01 năm nay) và đơn vị, xuất Excel 4 trang tính:

- Hồ sơ đang quản lý (đã nộp lưu, trong kho, chờ tiêu hủy) theo đơn vị: vĩnh viễn, có thời hạn, khác; giấy, điện tử;
  chưa vào kho; chờ tiêu hủy; số tờ/trang.
- Theo năm kết thúc. Sức chứa từng kho (hộp đang dùng so với sức chứa khai báo).
- Hoạt động trong kỳ: tiếp nhận nộp lưu, nhập kho, nhập dữ liệu cũ, khai thác theo hình thức, xét hủy, kiểm kê
  (thiếu, hư hỏng, thừa), điều chuyển theo loại. Hiện tại: hồ sơ hết hạn chưa xét hủy, phiếu quá hạn trả.

Mỗi lần xuất Excel ghi nhật ký. Chi nhánh dùng trang này làm báo cáo thống kê (02/12/2026). Nếu sau này có mẫu báo
cáo định kỳ bắt buộc, sẽ ánh xạ số liệu vào mẫu đó, không tự đặt chỉ tiêu.

## Nhật ký hệ thống

Ghi: đăng nhập/xuất, đăng nhập sai, tạm khóa, đổi/đặt lại mật khẩu, bị từ chối quyền, mọi lần tạo và sửa
đơn vị, người dùng, vai trò, phân công (giá trị trước và sau; không bao giờ ghi mật khẩu).

Chống sửa xóa bằng 3 lớp:
1. Ứng dụng chặn sửa và xóa.
2. Trigger PostgreSQL chặn UPDATE, DELETE, TRUNCATE trên bảng nhật ký.
3. Chuỗi băm SHA-256: mỗi dòng chứa mã băm dòng trước. Nếu ai có quyền chủ bảng tắt trigger để sửa hay xóa,
   lệnh `python manage.py kiem_tra_nhat_ky` (hoặc nút "Kiểm tra toàn vẹn") sẽ chỉ ra dòng bị sửa.

## Triển khai thật (lưu ý)

- `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` ngẫu nhiên dài, chạy sau HTTPS (Linux: Nginx + Gunicorn; Windows 11: Caddy +
  Waitress, xem `docs/HUONG_DAN_VAN_HANH.md` mục 1.3), `collectstatic`.
- **Tách 2 tài khoản PostgreSQL**: một tài khoản chủ sở hữu bảng chỉ dùng khi chạy `migrate`; ứng dụng chạy
  bằng tài khoản chỉ có SELECT/INSERT/UPDATE (không DELETE trên bảng nhật ký, không là chủ bảng), để không
  tắt được trigger. Kịch bản phân quyền cụ thể sẽ làm khi chi nhánh xác nhận hạ tầng máy chủ.
- Hiện tại (02/12/2026) máy chủ đặt **tạm trên máy tính cá nhân** và cần truy cập bằng điện thoại từ ngoài mạng nội
  bộ. Các rủi ro cần xử lý trước khi đưa dữ liệu thật vào:
  - Dữ liệu ngân hàng nằm trên máy cá nhân: cần mã hóa ổ đĩa, tài khoản máy có mật khẩu, khóa màn hình, phần mềm
    diệt virus, và chấp thuận của bộ phận CNTT/an toàn thông tin chi nhánh.
  - Mở truy cập từ Internet vào máy cá nhân là rủi ro lớn nhất: không mở cổng trực tiếp; nếu buộc phải dùng ngoài
    mạng, đi qua VPN của chi nhánh hoặc giải pháp được CNTT duyệt, luôn có HTTPS.
  - Máy tắt hoặc hỏng thì hệ thống ngừng: sao lưu phải chép sang một nơi khác máy đó (`SAO_LUU_DICH_2`).
  - Khi chuyển lên máy chủ chính thức: sao lưu, phục hồi vào máy mới bằng `phuc_hoi.sh`, kiểm tra nhật ký.

## Sao lưu và phục hồi

QĐ 424 (Đ27–29) yêu cầu 2 bản sao lưu độc lập, sao lưu hằng ngày và toàn bộ hằng tháng, kiểm tra định kỳ hằng quý.

```bash
# Sao lưu: CSDL + media + SHA256SUMS; tùy chọn mã hóa GPG và chép sang nơi thứ hai
SAO_LUU_DIR=/srv/sao_luu SAO_LUU_DICH_2=/mnt/o_thu_hai SAO_LUU_GIU_NGAY=400 scripts/sao_luu.sh

# Phục hồi vào CSDL MỚI (không ghi đè CSDL đang chạy), rồi tự kiểm tra chuỗi băm nhật ký.
# Mật khẩu PG_ADMIN_USER lấy từ ~/.pgpass hoặc PGPASSWORD; kịch bản không hỏi mật khẩu (tránh treo).
PG_ADMIN_USER=postgres scripts/phuc_hoi.sh /srv/sao_luu/20261202-031410 kho_hstl_phuc_hoi --media /srv/kho-hstl
```

Ví dụ cron: `30 22 * * * /srv/kho-hstl/scripts/sao_luu.sh`. Hiện bản sao lưu là bản đầy đủ mỗi lần
(CSDL nhỏ ở giai đoạn đầu); sao lưu gia tăng cho tệp số hóa sẽ làm ở giai đoạn số hóa. Mỗi quý nên chạy
thử `phuc_hoi.sh` vào CSDL tạm và lưu biên bản.

## Xóa bản nháp và xóa dữ liệu

Người dùng yêu cầu 22/12/2026, thay cho nguyên tắc "không xóa" ghi ở các mục trên. Mã nguồn: `apps/xoa_du_lieu`.

- **Bản nháp** (chưa trình, chưa ai phê duyệt): người có quyền lập có nút **Xóa** ở danh sách và trang chi tiết. Gồm danh
  mục hồ sơ nháp, hồ sơ đang lập, đợt nộp lưu chưa gửi, đợt nhập kho đang lập, phiếu yêu cầu đang lập hoặc bị trả lại,
  đợt kiểm kê đang kiểm, đợt điều chuyển đang lập, đợt xét hủy đang lập danh mục, dòng sổ M09 chưa duyệt, dòng sổ M11 chờ
  bên nhận xác nhận.
- **Đã dừng, đã hủy, không được duyệt** (đợt xét hủy, kiểm kê đã dừng; đợt điều chuyển đã hủy; phiếu không duyệt hoặc
  người lập đã hủy): xóa như bản nháp, không phải ghi lý do.
- **Đã phê duyệt**: khóa. Chỉ quyền `he_thong.xoa_tat_ca` (vai trò Quản trị hệ thống) xóa được, trong phạm vi đơn vị của
  phân công, phải ghi lý do. Trang **Quản trị hệ thống > Xóa dữ liệu** liệt kê mọi loại, chọn được nhiều dòng.
- Quản trị hệ thống xem được mọi trang nghiệp vụ (chỉ xem) để có nút Xóa ngay tại từng danh sách và trang chi tiết
  (`tai_khoan/migrations/0015`). Không lập, không duyệt. Bỏ bớt quyền xem ở trang Vai trò.
- Trang xác nhận nêu rõ dữ liệu nào mất theo. Hồ sơ và đợt nộp lưu được đánh dấu đã xóa; các loại khác xóa hẳn, nội dung đã
  xóa nằm trong dòng nhật ký "Xóa". Tệp PDF đã tải lên vẫn còn trong thư mục media.
- Đơn vị, người dùng, vị trí, hộp, phông chỉ xóa được khi không còn dữ liệu gắn với chúng. Phiếu đang có hồ sơ ở ngoài kho
  phải ghi nhận trả trước. Nhật ký hệ thống không ai xóa được.
- Trigger chặn xóa ở CSDL vẫn hoạt động; chỉ chức năng này mở khóa, trong đúng giao dịch xóa.

## Kiểm thử

```bash
python manage.py test tests
```

Tài khoản PostgreSQL cần quyền CREATEDB để tạo CSDL thử. Không dùng TransactionTestCase vì bảng nhật ký chặn TRUNCATE.
Nên chạy thêm `python manage.py test --shuffle` (đảo thứ tự) để phát hiện ca phụ thuộc thứ tự hoặc thời gian.

| Nhóm | Ca kiểm thử |
|---|---|
| Đăng nhập | đăng nhập đúng có ghi nhật ký; sai 5 lần bị tạm khóa kể cả khi sau đó nhập đúng; hết hạn khóa đăng nhập lại được; tên không tồn tại vẫn ghi nhật ký; bắt buộc đổi mật khẩu |
| Phân quyền | superuser không có quyền nghiệp vụ; phạm vi gồm đơn vị cấp dưới; quản trị không xem nhật ký; ngoài phạm vi bị 403 và ghi nhật ký; danh sách chỉ trong phạm vi; người không quyền bị 403; không tự giao vai trò; kết thúc phân công mất quyền ngay; phân công hết hạn; không tự khóa mình |
| Không xóa | đơn vị, người dùng, vai trò, phân công không xóa được; cây đơn vị không tạo vòng |
| Nhật ký | ứng dụng chặn sửa/xóa; trigger CSDL chặn UPDATE/DELETE/TRUNCATE; chuỗi băm phát hiện dòng bị sửa và bị xóa; ghi thay đổi trước/sau, không có mật khẩu; ghi đổi quyền vai trò; trang nhật ký cho Kiểm tra kiểm soát |
| Giao diện | các trang quản trị hiển thị; tạo người dùng bắt đổi mật khẩu; không tạo người dùng ngoài phạm vi |
| Danh mục | nhận dạng thời hạn; nhập CSV, XLSX; một lỗi thì không nhập dòng nào (trùng mã, ngoài 2–70 năm); thiếu cột; tệp QĐ 1876 kèm theo hợp lệ (256 dòng, 23 nhóm, 52 vĩnh viễn, 2 dòng khác); người không quyền bị 403; người nhập không tự ghi nhận; phải xác nhận đã đối chiếu; khóa sau ban hành ở ứng dụng và CSDL; phiên bản mới thay thế phiên bản cũ; ràng buộc số năm; trang hiển thị và tìm kiếm; chỉ nhận PDF |
| Nộp lưu | luồng đầy đủ qua giao diện (lập, thêm, chặn trùng mã, gửi, in M04 M05, tiếp nhận với số sửa tay); trả lại phải có lý do; người lập không tự tiếp nhận; chặn trùng số trong phông; hủy nháp giữ dòng; nhập tệp M04 một lỗi thì không nhập; phạm vi xem theo đơn vị; không xóa được ở ứng dụng và CSDL; bản quét chỉ nhận PDF |
| Nhập kho | luồng đầy đủ (lập đợt, thêm hồ sơ, in M06 M07, chỉ người quản lý kho được ghi trong đợt xác nhận, thiếu hộp thì không nhập, cập nhật từ/đến của hộp, sổ M10); kiêm nhiệm |
| Sổ cũ | đọc mốc và khoảng thời gian nhiều cách viết; đọc thời hạn, số tờ; đọc tệp giả theo bố cục sổ thật (tiêu đề ở dòng 7–8, cột BĐ-KT gộp 2 ô, thời hạn ghi lệch cột, dòng tiêu đề nhóm); năm mâu thuẫn để trống; nhập qua giao diện với gợi ý và chọn đơn vị, bỏ qua đơn vị; xóa tệp tạm; chặn nhập lại; lọc cần rà soát; sửa thời hạn khi rà soát; quyền |
| Tra cứu | tìm không dấu, nhiều từ; lọc thời hạn, hộp, năm; bỏ qua lọc đơn vị ngoài phạm vi; phòng ban xem hồ sơ phòng mình, không xem phòng khác |
| Khai thác | luồng đầy đủ qua giao diện (lập, gửi, kiểm tra, duyệt, tra tìm, giao, in M13 M14, sổ M12, nhận lại phải kiểm từng tờ); phải xác nhận lãnh đạo đã duyệt (tải bản quét không bắt buộc) và có hạn sử dụng; ai cũng lập được phiếu; trả lại, không duyệt phải có lý do; tách người lập, kiểm tra, duyệt; không giao hồ sơ đang dùng hoặc chưa vào kho; bản sao hoàn tất ngay; bản sao xác thực cần người ký; quá hạn; biên bản M15; phạm vi xem phiếu và tệp; lập thay người ngoài phải có giấy giới thiệu, giấy tờ tùy thân; không xóa được ở ứng dụng và CSDL; hủy phiếu chỉ người lập |
| Xét hủy | tính năm hết hạn theo năm kết thúc, đổi được bằng tham số; tách nhóm không tự xác định được; không hủy hồ sơ vĩnh viễn; thêm tay và trùng lặp phải giải trình; một hồ sơ một đợt mở; lọc theo phông; luồng đầy đủ M16–M21 (thiếu bản quét thì chặn, Hội đồng dưới 5 người, giữ lại phải có lý do, ngày quyết định không sau hôm nay); thẩm định bắt buộc khi đánh dấu; hồ sơ đang mượn chặn quyết định; sau quyết định không cho mượn, không dừng; giữ lại toàn bộ thì dừng đợt; không xóa ở ứng dụng và CSDL; luồng qua giao diện và in M16–M21; khóa sửa hồ sơ đã trình; phân quyền |
| Kiểm kê | chụp danh sách hộp gồm vị trí con; một hộp một đợt mở; phạm vi không có hộp; bắt buộc ghi đủ kết quả, hư hỏng phải ghi tình trạng; tách thiếu do đang mượn; hồ sơ thừa (trong hệ thống ở hộp khác, hoặc mô tả), chặn trùng; không tìm thấy hộp; sai vị trí; kết thúc phải kiểm đủ hộp, có thành phần; không đổi dữ liệu hồ sơ; dừng phải có lý do; không xóa ở ứng dụng và CSDL; luồng giao diện với quét mã hộp, biên bản; phân quyền |
| Điều chuyển | luồng lập, gửi, trả lại có lý do, xác nhận; người lập không tự xác nhận; hồ sơ chuyển đơn vị, giữ đơn vị cũ; một hồ sơ một đợt mở; không nhận hồ sơ đơn vị khác; chặn trùng mã ở đơn vị nhận; không hủy sau khi chuyển; không xóa; giao diện, biên bản, phân quyền; chuyển sang hộp kho khác (chặn hồ sơ đang mượn, ghi hộp cũ); chuyển ra chi nhánh khác (trạng thái mới, không còn ứng viên, không cho mượn); form bỏ trường không thuộc loại |
| Thống kê | tồn theo đơn vị, thời hạn, năm; không tính hồ sơ đã chuyển đi; lọc đơn vị; sức chứa kho; khai thác, điều chuyển trong kỳ (tính cho đơn vị cũ); kỳ không có hoạt động; kiểm tra ngày; xuất Excel 4 trang tính, ghi nhật ký; phân quyền |
| Kho | kho gốc tự tính; cây không vòng, kho là gốc, chặn trùng mã; sức chứa tính cả cấp dưới; di chuyển trong cùng giá đầy vẫn được; vào giá đầy bị chặn, bắt buộc lý do; lịch sử không sửa xóa được; phạm vi theo đơn vị quản lý kho; quét số hộp mở thẳng hộp; nhãn M08 có QR, loại hộp ngoài phạm vi, ghi nhật ký in nhãn; các trang kho; không ngừng vị trí còn hộp |
