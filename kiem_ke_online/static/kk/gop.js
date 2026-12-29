// Quy tắc gộp thao tác, giống hệt hàm gop() trong kkdt/goi.py: cùng một đối tượng thì (giờ, mã) lớn nhất thắng.
// Sửa một bên thì phải sửa bên kia.
(function (g) {
  "use strict";
  function khoa(e) { return (e.loai === "XOA_THUA" ? "THUA" : e.loai) + ":" + e.khoa; }
  g.gop = function (ds) {
    var kq = new Map();
    ds.forEach(function (e) {
      var k = khoa(e), c = kq.get(k);
      if (!c || e.luc > c.luc || (e.luc === c.luc && e.id > c.id)) kq.set(k, e);
    });
    return kq;
  };
})(window.KK = window.KK || {});
