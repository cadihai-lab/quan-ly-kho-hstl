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

  const tatCa = document.getElementById('chon-ca-trang');
  if (tatCa) {
    const o = document.querySelectorAll('input[name=id][form=form-lo]');
    const nut = document.getElementById('nut-sua-da-chon');
    function dem() {
      const n = Array.prototype.filter.call(o, function (x) { return x.checked; }).length;
      if (nut) { nut.disabled = n === 0; nut.textContent = 'Sửa thời hạn ' + n + ' hồ sơ đã chọn'; }
    }
    tatCa.addEventListener('change', function () { o.forEach(function (x) { x.checked = tatCa.checked; }); dem(); });
    o.forEach(function (x) { x.addEventListener('change', dem); });
    dem();
  }
})();
