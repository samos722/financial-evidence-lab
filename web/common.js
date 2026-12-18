'use strict';
const $ = id => document.getElementById(id);
const raw = JSON.parse($('data').textContent);
const money = n => n.toLocaleString('en-US', {
  maximumFractionDigits: 3
});
const signed = n => (n > 0 ? '+' : '') + money(n);
const e = s => String(s).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"',
  '&quot;').replaceAll("'", "&#39;");
const put = (id, html) => {
  $(id).innerHTML = html
};
const txt = (id, msg) => {
  $(id).textContent = msg
};
const tag = (s, ok = false) => '<span class="tag ' + (ok ? 'ok' : '') + '">' + e(s) + '</span>';
const line = (s, t, c = '') => '<div class="line ' + c + '"><div>' + s + '</div><b>' + t + '</b></div>';

function stats(id, items) {
  put(id, items.map(([k, v, h]) => '<div><small>' + e(k) + '</small><strong class="stat">' + e(v) +
    '</strong><span class="sub">' + e(h) + '</span></div>').join(''));
}

function tab(id) {
  for (const [button, section] of [
      ['orders', 'sales'],
      ['cash', 'annual'],
      ['historical', 'history-panel']
    ]) {
    if ($(section)) $(section).hidden = id !== button;
    $(button).setAttribute('aria-pressed', String(id === button));
  }
}
$('orders').onclick = () => tab('orders');
$('cash').onclick = () => tab('cash');
$('historical').onclick = () => tab('historical');
$('print').onclick = () => window.print();
txt('date', '报告截止日　' + raw.asof);
