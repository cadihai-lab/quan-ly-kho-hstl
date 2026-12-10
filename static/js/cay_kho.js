// Trang Kho: bảng dãy, kệ, tầng của từng kho chỉ tải khi người dùng mở mục "Danh sách dãy, kệ, tầng".
(function () {
  document.querySelectorAll("details.cay-kho[data-url]").forEach(function (d) {
    var da_tai = false;
    d.addEventListener("toggle", function () {
      if (!d.open || da_tai) return;
      da_tai = true;
      var o = d.querySelector(".cay-kho-noi-dung");
      fetch(d.getAttribute("data-url"), { headers: { "X-Cay-Kho": "1" }, credentials: "same-origin" })
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
        .then(function (html) { o.innerHTML = html; })
        .catch(function () {
          da_tai = false;
          o.innerHTML = '<p class="small text-danger mb-0">Không tải được danh sách. <a href="' +
            d.getAttribute("data-url") + '">Mở ở trang riêng</a></p>';
        });
    });
  });
})();
