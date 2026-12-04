// Kiểm kê từng hồ sơ bằng mã QR dán trên hồ sơ: quét (camera hoặc máy quét cầm tay) thì đánh dấu "Có" cho dòng
// hồ sơ đó trên trang. Chỉ thay đổi lựa chọn trên màn hình; người kiểm vẫn bấm "Lưu kết quả" để ghi.
(function () {
  var o = document.getElementById("quet-ho-so");
  if (!o) return;
  var tb = document.getElementById("quet-ho-so-tb"), dem = document.getElementById("quet-ho-so-dem");
  var hang = {}, tong = 0, daQuet = {};
  document.querySelectorAll("tr[data-ma]").forEach(function (tr) {
    var ma = tr.getAttribute("data-ma");
    if (ma) { hang[ma] = tr; tong++; }
  });
  function capNhatDem() { if (dem) dem.textContent = "Đã quét " + Object.keys(daQuet).length + "/" + tong + " hồ sơ có mã"; }
  function xuLy(ma) {
    ma = (ma || "").trim().toUpperCase();
    if (!ma) return "";
    var tr = hang[ma], bao;
    if (tr) {
      var r = tr.querySelector('input[type=radio][value="CO"]');
      if (r && !r.disabled) r.checked = true;
      tr.classList.add("table-success");
      daQuet[ma] = true;
      tr.scrollIntoView({ block: "center", behavior: "smooth" });
      bao = "✓ " + ma + ": có";
    } else {
      var tim = document.querySelector('input[name="tim"]');
      if (tim) tim.value = ma;
      bao = "⚠ " + ma + " không có trong danh sách ở đây theo hệ thống. Đã điền vào mục Ghi hồ sơ thừa bên dưới.";
    }
    if (tb) { tb.textContent = bao; tb.className = "small mt-1 " + (tr ? "text-success" : "text-danger"); }
    capNhatDem();
    return bao;
  }
  o.addEventListener("quet-qr", function (e) { o.setAttribute("data-ket-qua", xuLy(e.detail.ma)); });
  o.addEventListener("keydown", function (e) {   // máy quét cầm tay gõ mã rồi Enter
    if (e.key === "Enter") { e.preventDefault(); xuLy(o.value); o.select(); }
  });
  var nutThieu = document.getElementById("danh-dau-thieu");
  if (nutThieu) nutThieu.addEventListener("click", function () {
    // Chỉ chọn "Thiếu" cho dòng chưa có lựa chọn nào; người kiểm xem lại trước khi bấm "Lưu kết quả".
    var n = 0;
    document.querySelectorAll("tbody tr").forEach(function (tr) {
      var cac = tr.querySelectorAll('input[type=radio][name^="kq_"]');
      if (!cac.length || Array.prototype.some.call(cac, function (r) { return r.checked; })) return;
      var t = tr.querySelector('input[type=radio][value="THIEU"]');
      if (t && !t.disabled) { t.checked = true; tr.classList.add("table-warning"); n++; }
    });
    if (tb) { tb.textContent = "Đã chọn \"Thiếu\" cho " + n + " hồ sơ chưa quét. Xem lại rồi bấm \"Lưu kết quả\"."; tb.className = "small mt-1"; }
  });
  var dau = new URLSearchParams(location.search).get("quet");
  if (dau) xuLy(dau);
  capNhatDem();
})();
