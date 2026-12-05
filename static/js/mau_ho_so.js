// Trang điền mẫu M01–M03 không cần tài khoản: thêm dòng văn bản, giữ nháp trên máy (localStorage), không gửi lưu.
(function () {
  var form = document.getElementById("mau-ho-so");
  if (!form) return;
  var KHOA = "mau-ho-so-nhap";
  var than = document.querySelector("#bang-vb tbody");
  var mau = than.querySelector("tr").cloneNode(true);

  function themDong() {
    var tr = mau.cloneNode(true);
    tr.querySelectorAll("input").forEach(function (i) { i.value = ""; });
    tr.querySelector("[name=vb_stt]").value = than.querySelectorAll("tr").length + 1;
    than.appendChild(tr);
    return tr;
  }

  function luu() {
    var d = {o: {}, vb: []};
    form.querySelectorAll("input:not([name^=vb_]):not([type=hidden]), textarea, select").forEach(function (e) {
      if (e.name) d.o[e.name] = e.value;
    });
    than.querySelectorAll("tr").forEach(function (tr) {
      var h = {};
      tr.querySelectorAll("input").forEach(function (i) { h[i.name] = i.value; });
      d.vb.push(h);
    });
    try { localStorage.setItem(KHOA, JSON.stringify(d)); } catch (e) { /* bỏ qua */ }
  }

  function nap() {
    var d;
    try { d = JSON.parse(localStorage.getItem(KHOA) || "null"); } catch (e) { d = null; }
    if (!d) return;
    Object.keys(d.o || {}).forEach(function (k) {
      var e = form.elements[k];
      if (e && e.tagName) e.value = d.o[k];
    });
    (d.vb || []).forEach(function (h, n) {
      var tr = n === 0 ? than.querySelector("tr") : themDong();
      Object.keys(h).forEach(function (k) { var i = tr.querySelector("[name=" + k + "]"); if (i) i.value = h[k]; });
    });
  }

  document.getElementById("them-dong").addEventListener("click", function () { themDong(); luu(); });
  document.getElementById("xoa-nhap").addEventListener("click", function () {
    try { localStorage.removeItem(KHOA); } catch (e) { /* bỏ qua */ }
    form.reset();
    than.querySelectorAll("tr").forEach(function (tr, n) { if (n > 0) tr.remove(); });
  });
  form.addEventListener("input", luu);
  form.addEventListener("change", luu);
  nap();
})();
