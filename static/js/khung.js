// Khung giao diện: đánh dấu mục menu đang mở và thu gọn thanh bên trái (chỉ lưu lựa chọn trên máy này).
(function () {
  var duong = location.pathname, tot = null, dai = -1;
  document.querySelectorAll(".menu-ben a.muc").forEach(function (a) {
    // data-cung-nhom: các đường dẫn khác cũng thuộc mục này (ví dụ /ho-so/mo/ thuộc "Lập hồ sơ").
    [new URL(a.href, location.href).pathname].concat((a.getAttribute("data-cung-nhom") || "").split(" ").filter(Boolean))
      .forEach(function (p) {
        var khop = a.hasAttribute("data-chinh-xac") ? duong === p : duong.indexOf(p) === 0;
        if (khop && p.length > dai) { tot = a; dai = p.length; }
      });
  });
  if (tot) { tot.classList.add("dang-mo"); tot.setAttribute("aria-current", "page"); }

  var nut = document.getElementById("nut-thu-gon"), KHOA = "kho-hstl-thu-gon";
  function dat(gon) {
    // Lớp đặt trên <html> (đoạn mã nhỏ trong <head> đặt sẵn trước khi vẽ trang, nên menu không bị nhảy khi tải).
    document.documentElement.classList.toggle("ben-thu-gon", gon);
    if (nut) nut.setAttribute("aria-pressed", gon ? "true" : "false");
  }
  dat(document.documentElement.classList.contains("ben-thu-gon"));
  if (nut) nut.addEventListener("click", function () {
    var gon = !document.documentElement.classList.contains("ben-thu-gon");
    dat(gon);
    try { localStorage.setItem(KHOA, gon ? "1" : "0"); } catch (e) { /* bỏ qua */ }
  });
  document.querySelectorAll(".menu-ben a.muc").forEach(function (a) {
    a.setAttribute("title", a.textContent.trim());
  });
})();
