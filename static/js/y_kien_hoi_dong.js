// Ý kiến thành viên Hội đồng xét hủy: đánh dấu "Giữ lại" thì hiện ô lý do (bắt buộc), bỏ dấu thì ẩn.
(function () {
  "use strict";
  var form = document.getElementById("form-y-kien");
  if (!form) return;
  function dat(o, bam) {
    var lyDo = form.elements["ly_do_" + o.value];
    lyDo.hidden = !o.checked;
    lyDo.required = o.checked;
    if (bam && o.checked) lyDo.focus();
  }
  form.querySelectorAll('input[name="giu_lai"]').forEach(function (o) { dat(o, false); });
  form.addEventListener("change", function (e) { if (e.target.name === "giu_lai") dat(e.target, true); });
})();
