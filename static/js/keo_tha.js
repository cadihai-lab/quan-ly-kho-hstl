/* Ô kéo thả tệp cho mọi <input type="file" data-keo-tha> (người dùng 17/12/2026: thả tệp vào cho tiện).
   Thả tệp hoặc bấm chọn tệp; có data-tu-gui thì chọn xong là gửi luôn để xem trước. */
(function () {
  var o = document.querySelectorAll('input[type="file"][data-keo-tha]');
  if (!o.length) return;
  o.forEach(function (inp) {
    if (!inp.id) inp.id = "tep-" + Math.random().toString(36).slice(2, 8);
    var vung = document.createElement("label");
    vung.className = "vung-keo-tha";
    vung.htmlFor = inp.id;
    vung.innerHTML = '<span class="vkt-bieu" aria-hidden="true">&#8682;</span>' +
      '<span class="vkt-chu"><b>Kéo thả tệp vào đây</b> hoặc bấm để chọn tệp</span>' +
      '<span class="vkt-ten small text-muted"></span>';
    inp.parentNode.insertBefore(vung, inp);
    inp.classList.add("visually-hidden");
    var ten = vung.querySelector(".vkt-ten");
    if (inp.accept) ten.textContent = "Nhận: " + inp.accept.split(",").join(" ");
    function chon() {
      if (!inp.files || !inp.files.length) return;
      if (window.kiemTraKichThuocTep && !window.kiemTraKichThuocTep(inp)) return;
      vung.classList.add("da-chon");
      ten.textContent = "Đã chọn: " + inp.files[0].name;
      if (inp.hasAttribute("data-tu-gui") && inp.form) {
        vung.classList.add("dang-gui");
        ten.textContent = "Đang tải lên và kiểm tra: " + inp.files[0].name + " …";
        if (inp.form.requestSubmit) inp.form.requestSubmit(); else inp.form.submit();
      }
    }
    inp.addEventListener("change", chon);
    ["dragenter", "dragover"].forEach(function (s) {
      vung.addEventListener(s, function (e) { e.preventDefault(); vung.classList.add("dang-keo"); });
    });
    ["dragleave", "dragend"].forEach(function (s) {
      vung.addEventListener(s, function () { vung.classList.remove("dang-keo"); });
    });
    vung.addEventListener("drop", function (e) {
      e.preventDefault();
      vung.classList.remove("dang-keo");
      var f = e.dataTransfer && e.dataTransfer.files;
      if (!f || !f.length) return;
      try {
        var dt = new DataTransfer();
        dt.items.add(f[0]);
        inp.files = dt.files;
      } catch (loi) { inp.files = f; }
      chon();
    });
  });
  // Thả trượt ra ngoài ô: không để trình duyệt mở tệp thay cho trang.
  window.addEventListener("dragover", function (e) { e.preventDefault(); });
  window.addEventListener("drop", function (e) { if (!e.target.closest || !e.target.closest(".vung-keo-tha")) e.preventDefault(); });
})();
