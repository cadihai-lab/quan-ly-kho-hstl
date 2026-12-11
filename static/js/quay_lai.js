// Nút mũi tên "Quay lại": về trang người dùng vừa xem trước đó trong cửa sổ này.
// Ứng dụng cài trên máy (PWA) không có nút Back, nên ghi lại các trang đã xem vào sessionStorage (chỉ cửa sổ này).
// - Tải lại trang, hoặc lưu biểu mẫu rồi quay về cùng trang: không ghi thêm.
// - Về đúng trang liền trước (bấm nút này, hay lưu xong trang Sửa rồi về trang chi tiết): bỏ trang trên cùng,
//   để bấm tiếp không quay vòng giữa trang chi tiết và trang Sửa.
// Không có trang trước (mở từ đường dẫn, mã QR...) thì nút đi tới trang cha do máy chủ tính sẵn (href).
(function () {
  var KHOA = "kho-hstl-lich-su", TOI_DA = 40;
  var day = [];
  try { day = JSON.parse(sessionStorage.getItem(KHOA) || "[]"); } catch (e) { day = []; }
  if (!Array.isArray(day)) day = [];

  var nay = location.pathname + location.search;
  // Tên trang: tiêu đề lớn (h1) trên trang, không có thì lấy tiêu đề cửa sổ.
  var h1 = document.querySelector("main h1");
  var ten = ((h1 && h1.textContent) || (document.title || "").split(" · ")[0].split("<")[0]).replace(/\s+/g, " ").trim();
  if (location.pathname === "/") ten = "Tổng quan";
  if (ten.length > 60) ten = ten.slice(0, 57) + "…";
  var n = day.length;
  if (n && day[n - 1].u === nay) {
    day[n - 1].t = ten;
  } else if (n > 1 && day[n - 2].u === nay) {
    day.pop();
    day[day.length - 1].t = ten;
  } else {
    day.push({ u: nay, t: ten });
    if (day.length > TOI_DA) day = day.slice(day.length - TOI_DA);
  }
  try { sessionStorage.setItem(KHOA, JSON.stringify(day)); } catch (e) { /* bỏ qua */ }

  var truoc = day.length > 1 ? day[day.length - 2] : null;
  document.querySelectorAll("[data-quay-lai]").forEach(function (a) {
    if (!truoc) return;  // giữ href trang cha
    a.href = truoc.u;
    var nhan = a.querySelector(".quay-lai-ten");
    if (nhan && truoc.t) nhan.textContent = truoc.t;
    a.setAttribute("title", "Quay lại: " + (truoc.t || "trang trước"));
    a.setAttribute("aria-label", "Quay lại: " + (truoc.t || "trang trước"));
  });
})();
