/* Báo ngay khi tệp chọn vượt giới hạn, không gửi lên máy chủ. Tệp quá lớn bị Caddy chặn (413) trước khi tới ứng dụng,
   trình duyệt chỉ hiện trang trắng "trang này không hoạt động". Máy chủ vẫn kiểm tra lại. */
(function () {
  var the = document.currentScript;
  var mb = the && parseInt(the.getAttribute("data-toi-da-mb"), 10);
  if (!mb) return;

  // Trả về false và bỏ tệp đã chọn nếu tệp quá lớn.
  function kiemTra(inp) {
    var cu = inp.parentNode.querySelector(".loi-kich-thuoc-tep");
    if (cu) cu.remove();
    for (var i = 0; inp.files && i < inp.files.length; i++) {
      var f = inp.files[i];
      if (f.size <= mb * 1024 * 1024) continue;
      var loi = document.createElement("div");
      loi.className = "loi-kich-thuoc-tep text-danger small mt-1";
      loi.setAttribute("role", "alert");
      loi.textContent = "Tệp " + f.name + " nặng " + (f.size / 1048576).toFixed(1).replace(".", ",") + " MB, quá giới hạn " +
        mb + " MB nên chưa tải lên. Hãy quét lại ở độ phân giải thấp hơn (200 dpi, đen trắng) hoặc nén tệp.";
      inp.value = "";
      inp.parentNode.insertBefore(loi, inp.nextSibling);
      return false;
    }
    return true;
  }
  window.kiemTraKichThuocTep = kiemTra;

  // Giai đoạn capture: chạy trước keo_tha.js (chọn xong gửi luôn).
  document.addEventListener("change", function (e) {
    if (e.target.type === "file") kiemTra(e.target);
  }, true);
})();
