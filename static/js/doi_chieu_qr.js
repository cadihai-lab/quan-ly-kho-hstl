// Đối chiếu tài liệu bằng quét QR trên màn hình (không ghi gì lên máy chủ): form[data-doi-chieu="#bang"] tìm dòng
// tr[data-ma] có mã trùng (không phân biệt hoa thường), đánh dấu đã quét và đếm. Cảnh báo mã không có trong bảng
// hoặc dòng có data-giu-lai (Hội đồng đề nghị giữ lại).
(function () {
  document.querySelectorAll("form[data-doi-chieu]").forEach(function (form) {
    var bang = document.querySelector(form.getAttribute("data-doi-chieu"));
    var kq = form.querySelector("[data-doi-chieu-ket-qua]");
    var o = form.querySelector("input[name=ma]");
    if (!bang || !o) return;
    var dong = Array.prototype.slice.call(bang.querySelectorAll("tr[data-ma]"));
    var canQuet = dong.filter(function (tr) { return tr.getAttribute("data-ma") && !tr.hasAttribute("data-giu-lai"); });
    var daQuet = {};
    function chuan(s) { return (s || "").trim().toUpperCase(); }
    function bao(chu, loai) {
      var n = Object.keys(daQuet).length;
      kq.innerHTML = "";
      var a = document.createElement("div");
      a.className = "alert py-1 px-2 mb-1 alert-" + loai; a.textContent = chu; kq.appendChild(a);
      var d = document.createElement("div");
      d.textContent = "Đã quét " + n + "/" + canQuet.length + " hồ sơ cần hủy.";
      if (n === canQuet.length && n > 0) d.className = "text-success fw-semibold";
      kq.appendChild(d);
    }
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var ma = chuan(o.value);
      o.value = "";
      if (!ma) return;
      var tr = dong.filter(function (x) { return chuan(x.getAttribute("data-ma")) === ma; });
      if (!tr.length) { bao("Mã " + ma + " KHÔNG có trong danh mục hủy. Để riêng, không hủy.", "danger"); return; }
      if (tr[0].hasAttribute("data-giu-lai")) { bao("Mã " + ma + ": Hội đồng đề nghị GIỮ LẠI. Không hủy.", "warning"); return; }
      tr.forEach(function (x) { x.classList.add("table-info"); });
      var lan = daQuet[ma];
      daQuet[ma] = true;
      bao(lan ? "Mã " + ma + " đã quét trước đó." : "Đúng: " + ma + " có trong danh mục.", lan ? "secondary" : "success");
      o.focus();
    });
  });
})();
