// Dữ liệu lưu trên điện thoại (IndexedDB): "chung" (phiên, gói, số thứ tự), "sk" (thao tác máy chủ đã nhận),
// "cho" (thao tác chưa gửi). Trình duyệt không cho lưu thì giữ trong bộ nhớ và báo người dùng.
(function (g) {
  "use strict";
  var NGAN = ["chung", "sk", "cho"], mo = null;
  function db() {
    mo = mo || new Promise(function (ok, loi) {
      var q = indexedDB.open("kiem-ke", 1);
      q.onupgradeneeded = function () { NGAN.forEach(function (n) { q.result.createObjectStore(n); }); };
      q.onsuccess = function () { ok(q.result); };
      q.onerror = function () { loi(q.error); };
    });
    return mo;
  }
  // viec(stores) chạy trong một giao dịch; xong khi dữ liệu đã nằm trên máy.
  function giao(cheDo, viec) {
    return db().then(function (d) {
      return new Promise(function (ok, loi) {
        var t = d.transaction(NGAN, cheDo), s = {}, ra;
        NGAN.forEach(function (n) { s[n] = t.objectStore(n); });
        t.oncomplete = function () { ok(typeof ra === "function" ? ra() : ra); };
        t.onerror = t.onabort = function () { loi(t.error); };
        ra = viec(s);
      });
    });
  }
  g.kho = {
    doc: function () {
      return giao("readonly", function (s) {
        var phien = s.chung.get("phien"), goi = s.chung.get("goi"), seq = s.chung.get("seq"), sk = s.sk.getAll(), cho = s.cho.getAll();
        return function () { return { phien: phien.result, goi: goi.result, seq: seq.result || 0, sk: sk.result, cho: cho.result }; };
      });
    },
    moDot: function (phien, goi) {
      return giao("readwrite", function (s) {
        NGAN.forEach(function (n) { s[n].clear(); });
        s.chung.put(phien, "phien"); s.chung.put(goi, "goi"); s.chung.put(0, "seq");
      });
    },
    doiThe: function (phien) { return giao("readwrite", function (s) { s.chung.put(phien, "phien"); }); },
    themCho: function (ds) { return giao("readwrite", function (s) { ds.forEach(function (e) { s.cho.put(e, e.id); }); }); },
    nhan: function (moi, bo, seq) {
      return giao("readwrite", function (s) {
        moi.forEach(function (e) { s.sk.put(e, e.id); });
        bo.forEach(function (id) { s.cho.delete(id); });
        s.chung.put(seq, "seq");
      });
    },
    xoa: function () { return giao("readwrite", function (s) { NGAN.forEach(function (n) { s[n].clear(); }); }); }
  };
})(window.KK = window.KK || {});
