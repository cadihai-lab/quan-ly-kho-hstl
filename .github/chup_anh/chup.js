// Chụp ảnh màn hình từ bản sao dữ liệu thật (chỉ đọc), che bớt họ tên và số tài khoản khách hàng.
const { chromium, devices } = require('playwright');
const fs = require('fs');
const B = 'http://127.0.0.1:8000', OUT = process.argv[2] + '/';
const MK = process.env.MK_CHUP;
const ids = JSON.parse(fs.readFileSync('/tmp/ids.json'));
const TEN = JSON.parse(fs.readFileSync('/tmp/ten_kh.json'));
const che = async (p) => p.evaluate((TEN) => {
  const anTen = (s) => s.split(/\s+/).map((w, i) => i === 0 ? w : w[0] + '***').join(' ');
  // Ghép mọi đoạn chữ trên trang (kể cả chữ bị tô đậm tách ra) để tìm và che họ tên, số tài khoản
  const nodes = []; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n, S = ''; const st = [];
  while ((n = w.nextNode())) { st.push(S.length); nodes.push(n); S += n.nodeValue; }
  const m = [];
  for (const t of TEN) { let i = 0; while ((i = S.indexOf(t, i)) >= 0) { m.push([i, i + t.length, anTen(t)]); i += t.length; } }
  const re = /(?<!\d)(\d{7})(\d{4})(\d{2})(?!\d)/g; let r;
  while ((r = re.exec(S))) m.push([r.index, r.index + 13, r[1] + '••••' + r[3]]);
  m.sort((x, y) => y[0] - x[0]);
  let last = Infinity;
  for (const [a, b, rep] of m) {
    if (b > last) continue; last = a;
    let k = st.length - 1; while (st[k] > a) k--;
    let first = true;
    for (let j = k; j < nodes.length && st[j] < b; j++) {
      const v = nodes[j].nodeValue, s0 = st[j];
      const x = Math.max(a - s0, 0), y = Math.min(b - s0, v.length);
      nodes[j].nodeValue = v.slice(0, x) + (first ? rep : '') + v.slice(y); first = false;
    }
  }
  const sua = (s) => { for (const t of TEN) if (s.includes(t)) s = s.split(t).join(anTen(t)); return s.replace(/(?<!\d)(\d{7})\d{4}(\d{2})(?!\d)/g, '$1••••$2'); };
  document.querySelectorAll('input').forEach(i => { if (i.value) i.value = sua(i.value); });
  document.querySelectorAll('tr, li').forEach(e => { if (/baocao\.chupanh/.test(e.textContent) && e.textContent.length < 600) e.style.display = 'none'; });
  document.querySelectorAll('body *').forEach(e => { const c = getComputedStyle(e); if (c.position === 'fixed' && e.getBoundingClientRect().top > 300 && e.getBoundingClientRect().left > 600) e.style.display = 'none'; });
}, TEN);
(async () => {
  const br = await chromium.launch({ args: ['--lang=vi-VN'] });
  const mk = async (mobile) => {
    const opt = mobile ? { ...devices['Pixel 7'] } : { viewport: { width: 1366, height: 800 }, deviceScaleFactor: 1.4 };
    opt.locale = 'vi-VN'; opt.timezoneId = 'Asia/Ho_Chi_Minh';
    const c = await br.newContext(opt); return { c, p: await c.newPage() };
  };
  const login = async (p) => { await p.goto(B + '/tai-khoan/dang-nhap/'); await p.fill('input[name=username]', 'baocao.chupanh'); await p.fill('input[name=password]', MK);
    await Promise.all([p.waitForNavigation(), p.click('button[type=submit]')]); };
  const q = (s) => '/ho-so/?q=' + encodeURIComponent(s);
  const pc = await mk(false);
  await pc.p.goto(B + '/tai-khoan/dang-nhap/'); await pc.p.waitForTimeout(300); await pc.p.screenshot({ path: OUT + '00_dang_nhap.png' });
  await login(pc.p);
  const L = [
    ['01_tong_quan', '/'], ['02_tra_cuu', '/ho-so/'],
    ['03_tim_ten', q('Hoàng Thị Hòa'), 1500], ['04_tim_so', q('4700208001890'), 1100],
    ['05_tim_cum', q('"Hoàng Thị Hòa" KTNQ'), 1300], ['06_tim_ngay', q('02/05/2024'), 1300],
    ['06b_tim_the', q('phát hành lại thẻ 2024'), 1300],
    ['07_chi_tiet_vb', `/ho-so/${ids.hs}/?vb=${ids.vb}#vb-${ids.vb}`, 0, 'vb'], ['07b_chi_tiet_dau', `/ho-so/${ids.hs}/`],
    ['07c_chi_tiet_muc_luc', `/ho-so/${ids.hs}/`, 0, 'ml'],
    ['08_dang_lap', '/ho-so/dang-lap/'], ...(ids.lap ? [['09_lap_muc_luc', `/ho-so/${ids.lap}/lap/`, 1500]] : []),
    ['10_nop_luu', '/ho-so/nop-luu/'], ['11_nhap_kho', '/ho-so/nhap-kho/'], ['11b_nhap_tep', '/ho-so/nhap-kho/tu-tep/'],
    ['12_danh_muc', '/danh-muc/'], ['13_kho', '/kho/'],
    ...(ids.vh ? [['13b_so_do', `/kho/vi-tri/${ids.vh}/`]] : []), ...(ids.hr ? [['13c_so_do_hr', `/kho/vi-tri/${ids.hr}/`]] : []),
    ['14_hop', '/kho/hop/'],
    ['15_ra_vao', '/kho/so-ra-vao/'], ['16_chia_khoa', '/kho/so-chia-khoa/'], ['17_khai_thac', '/khai-thac/'],
    ['18_kiem_ke', '/kiem-ke/'], ['19_dieu_chuyen', '/dieu-chuyen/'], ['20_xet_huy', '/xet-huy/'], ['20b_het_han', '/xet-huy/het-han/'],
    ['21_thong_ke', '/bao-cao/', 2400], ['22_don_vi', '/don-vi/'], ['23_nguoi_dung', '/tai-khoan/nguoi-dung/'],
    ['24_vai_tro', '/tai-khoan/vai-tro/'], ['25_nhat_ky', '/nhat-ky/'], ['27_du_lieu_cu', '/ho-so/du-lieu-cu/'],
  ];
  for (const [n, u, h, kieu] of L) {
    const r = await pc.p.goto(B + u); await pc.p.waitForTimeout(700); await che(pc.p);
    if (kieu === 'vb') { await pc.p.evaluate((id) => { const e = document.getElementById('vb-' + id); if (e) e.scrollIntoView({ block: 'center' }); }, ids.vb); await pc.p.waitForTimeout(300); await pc.p.screenshot({ path: OUT + n + '.png' }); }
    else if (kieu === 'ml') { await pc.p.evaluate(() => { const t = [...document.querySelectorAll('h2,h3')].find(e => /mục lục/i.test(e.textContent)); if (t) t.scrollIntoView({ block: 'start' }); }); await pc.p.waitForTimeout(300); await pc.p.screenshot({ path: OUT + n + '.png' }); }
    else if (h) { const H = await pc.p.evaluate(() => document.documentElement.scrollHeight); await pc.p.screenshot({ path: OUT + n + '.png', fullPage: true, clip: { x: 0, y: 0, width: 1366, height: Math.min(H, h) } }); }
    else await pc.p.screenshot({ path: OUT + n + '.png' });
    console.log(n, r.status(), pc.p.url().replace(B, ''));
  }
  const an = await mk(false);
  for (const [n, s] of [['28_cong_khai_tim', 'Hoàng Thị Hòa'], ['28b_cong_khai', 'thẻ 2024']]) {
    await an.p.goto(B + '/tra-cuu/?q=' + encodeURIComponent(s)); await an.p.waitForTimeout(400); await che(an.p); await an.p.screenshot({ path: OUT + n + '.png' }); }
  const mo = await mk(true); await login(mo.p);
  await mo.p.goto(B + q('Hoàng Thị Hòa')); await mo.p.waitForTimeout(500); await che(mo.p); await mo.p.screenshot({ path: OUT + '29_dt_tim.png' });
  // văn bản lấy chữ để viết báo cáo (số liệu trên trang)
  const txt = {};
  for (const [n, u] of [['tong_quan', '/'], ['thong_ke', '/bao-cao/'], ['tim_ten', q('Hoàng Thị Hòa')], ['tim_ngay', q('02/05/2024')], ['tim_the', q('phát hành lại thẻ 2024')], ['tra_cuu', '/ho-so/'], ['kho', '/kho/'], ['khai_thac', '/khai-thac/'], ['nguoi_dung', '/tai-khoan/nguoi-dung/'], ['danh_muc', '/danh-muc/'], ['dang_lap', '/ho-so/dang-lap/'], ['nop_luu', '/ho-so/nop-luu/'], ['nhap_kho', '/ho-so/nhap-kho/'], ['hop', '/kho/hop/'], ['xet_huy', '/xet-huy/'], ['het_han', '/xet-huy/het-han/'], ['kiem_ke', '/kiem-ke/'], ['dieu_chuyen', '/dieu-chuyen/'], ['don_vi', '/don-vi/']]) {
    await pc.p.goto(B + u); await che(pc.p); txt[n] = (await pc.p.innerText('main').catch(() => pc.p.innerText('body'))).slice(0, 6000);
  }
  fs.writeFileSync(OUT + 'van_ban_trang.json', JSON.stringify(txt, null, 1));
  await br.close();
})();
