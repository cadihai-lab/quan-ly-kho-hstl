// Sửa thời hạn: chỉ hiện nhóm ô ứng với cách đã chọn (danh mục / nhập tay); ô số năm chỉ dùng khi chọn "Số năm".
// Danh sách hồ sơ: ô "chọn cả trang" tích/bỏ mọi ô chọn hồ sơ.
(function () {
  const radios = document.querySelectorAll('[data-thoi-han-cach] input[type=radio]');
  function capNhat() {
    const chon = document.querySelector('[data-thoi-han-cach] input[type=radio]:checked');
    document.querySelectorAll('[data-thoi-han-nhom]').forEach(function (el) {
      el.hidden = !chon || el.dataset.thoiHanNhom !== chon.value;
    });
    const th = document.getElementById('id_thoi_han'), sn = document.getElementById('id_so_nam');
    if (th && sn) sn.disabled = th.value !== 'SO_NAM';
  }
  radios.forEach(function (r) { r.addEventListener('change', capNhat); });
  const th = document.getElementById('id_thoi_han');
  if (th) th.addEventListener('change', capNhat);
  if (radios.length) capNhat();

  // Thanh "n hồ sơ đã chọn" chỉ hiện khi đã chọn ít nhất một hồ sơ (ghim dưới màn hình).
  const tatCa = [document.getElementById('chon-ca-trang'), document.getElementById('chon-ca-trang-dt')].filter(Boolean);
  if (tatCa.length) {
    const o = document.querySelectorAll('input[name=id][form=form-lo]');
    const thanh = document.getElementById('form-lo');
    const so = thanh && thanh.querySelector('[data-so-chon]');
    function dem() {
      const n = Array.prototype.filter.call(o, function (x) { return x.checked; }).length;
      if (thanh) thanh.hidden = n === 0;
      if (so) so.textContent = n;
      tatCa.forEach(function (t) { t.checked = n > 0 && n === o.length; t.indeterminate = n > 0 && n < o.length; });
    }
    tatCa.forEach(function (t) {
      t.addEventListener('change', function () { o.forEach(function (x) { x.checked = t.checked; }); dem(); });
    });
    o.forEach(function (x) { x.addEventListener('change', dem); });
    const bo = thanh && thanh.querySelector('[data-bo-chon]');
    if (bo) bo.addEventListener('click', function () { o.forEach(function (x) { x.checked = false; }); dem(); });
    dem();
  }
})();
