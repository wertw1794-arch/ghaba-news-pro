let rows = [], cur = 'الكل';
const defImg = 'https://placehold.co';

setInterval(() => {
  const d = new Date();
  const c = document.getElementById('clk');
  if (c) c.textContent = 'دمشق ' + d.toTimeString().slice(0, 8);
}, 500);

function ago(ts) {
  const m = Math.floor((Date.now() - ts * 1000) / 60000);
  if (m < 1) return 'الآن';
  if (m === 1) return 'منذ دقيقة';
  if (m === 2) return 'منذ دقيقتين';
  if (m <= 10) return 'منذ ' + m + ' دقائق';
  if (m < 60) return 'منذ ' + m + ' دقيقة';
  const h = Math.floor(m / 60);
  return h < 24 ? 'منذ ' + h + ' ساعة' : 'منذ ' + Math.floor(h / 24) + ' يوم';
}

function draw(items) {
  const g = document.getElementById('gd');
  g.innerHTML = '';
  [...items].sort((a, b) => (b.ts || 0) - (a.ts || 0)).forEach(it => {
    const c = document.createElement('article');
    c.className = 'card';
    c.innerHTML = `<img src="${it.image || defImg}" onerror="this.src='${defImg}'"><div class="cb"><span class="bdg">${it.category}</span><h3>${it.title}</h3><p>${it.summary}</p><div class="cf"><button class="btn">اقرأ المقال</button><div><span>${it.source}</span><span class="tm" data-ts="${it.ts}">${ago(it.ts)}</span></div></div></div>`;
    c.querySelector('.btn').onclick = () => openM(it);
    g.appendChild(c);
  });
}

function openM(it, bk) {
  document.getElementById('mc').textContent = it.category + ' • ' + it.source;
  document.getElementById('mi').src = it.image || defImg;
  document.getElementById('mt').textContent = it.title;
  document.getElementById('mdsc').textContent = it.summary;
  document.getElementById('ml').href = it.url;
  document.getElementById('md').style.display = 'block';
  if (!bk) history.pushState({ id: it.id }, '', '#s-' + it.id);
}

function clsM(bk) {
  const m = document.getElementById('md');
  if (m.style.display === 'block') {
    m.style.display = 'none';
    if (!bk && location.hash.startsWith('#s-')) history.back();
  }
}
window.onpopstate = () => clsM(true);

function setCat(c, b) {
  cur = c;
  document.querySelectorAll('#nb button').forEach(x => x.classList.remove('active'));
  if (b) b.classList.add('active');
  draw(c === 'الكل' ? rows : rows.filter(x => x.category === c));
}

function loadArch(v) {
  const f = v === 'live' ? 'news.json?t=' + Date.now() : 'archive/' + v + '.json?t=' + Date.now();
  fetch(f).then(r => r.json()).then(d => {
    rows = d;
    setCat(cur);
    document.getElementById('mq').innerHTML = d.slice(0, 12).map(a => '🔴 ' + a.title).join(' &nbsp;&nbsp;•&nbsp;&nbsp; ');
  });
}

fetch('rates.json?t=' + Date.now()).then(r => r.json()).then(d => {
  if (d.usd) document.getElementById('u').textContent = d.usd;
  if (d.eur) document.getElementById('e').textContent = d.eur;
  if (d.gold) document.getElementById('g').textContent = d.gold;
});

fetch('archive/index.json?t=' + Date.now()).then(r => r.json()).then(ds => {
  const s = document.getElementById('arch');
  ds.forEach(d => s.innerHTML += `<option value="${d}">📅 ${d}</option>`);
}).catch(() => {});

loadArch('live');
setInterval(() => {
  document.querySelectorAll('.tm').forEach(e => e.textContent = ago(Number(e.dataset.ts)));
  if (document.getElementById('arch').value === 'live') loadArch('live');
}, 30000);
