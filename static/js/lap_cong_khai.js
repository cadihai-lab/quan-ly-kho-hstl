// Ghi nhớ trên máy này các hồ sơ đã mở không đăng nhập (đường dẫn riêng), để mở lại nhanh. Chỉ lưu ở trình duyệt.
(function () {
  var KHOA = "ho-so-mo-khong-dang-nhap";
  function doc() { try { return JSON.parse(localStorage.getItem(KHOA) || "[]"); } catch (e) { return []; } }
  var trang = document.querySelector("[data-ho-so-cong-khai]");
  if (trang) {
    var ds = doc().filter(function (x) { return x.u !== location.pathname; });
    ds.unshift({u: location.pathname, t: trang.getAttribute("data-ho-so-cong-khai")});
    try { localStorage.setItem(KHOA, JSON.stringify(ds.slice(0, 30))); } catch (e) { /* bỏ qua */ }
  }
  var hop = document.getElementById("ho-so-tren-may");
  if (hop) {
    var ds2 = doc();
    if (!ds2.length) return;
    var ul = hop.querySelector("ul");
    ds2.forEach(function (x) {
      var li = document.createElement("li"), a = document.createElement("a");
      a.href = x.u; a.textContent = x.t || x.u; li.appendChild(a); ul.appendChild(li);
    });
    hop.hidden = false;
  }
})();
