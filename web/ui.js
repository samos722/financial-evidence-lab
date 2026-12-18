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

function tab(sales) {
  $('sales').hidden = !sales;
  $('annual').hidden = sales;
  $('orders').setAttribute('aria-pressed', String(sales));
  $('cash').setAttribute('aria-pressed', String(!sales));
}
$('orders').onclick = () => tab(true);
$('cash').onclick = () => tab(false);
$('print').onclick = () => window.print();
txt('date', '报告截止日　' + raw.asof);
const cut = {
  conflict: ['验收证据冲突', '核对客户实际验收记录、原订单和补充协议。内部日期可能只是出库日。'],
  missing: ['缺客户验收记录', '索取签收与验收底稿，排查资料迟交。缺证不能推定未验收。'],
  late: ['客户期后验收', '核实实际完成日、验收期限和例外条款，核对后续冲回。'],
  prior: ['客户期前验收', '核对原单归属及跨期入账原因。'],
  terms: ['验收条件未知', '先确认有效合同版本及是否有实质验收条件。'],
  outside: ['不适用验收测试', '另查交货或其他履约条件，本项未覆盖。'],
  supported: ['有年内验收记录', '核验客户身份与合同版本。年内记录不能证明全部收入条件成立。']
};
const pay = {
  matched: '已见等额回款',
  overdue: '已过账期，未见回款',
  not_due: '未过账期，未见回款',
  difference: '回款金额不符'
};
const source = {
  customer: '客户验收',
  internal: '内部验收',
  bank: '银行回款'
};
const flag = {
  receivables: '期末应收相对收入上升。查客户集中、账龄和信用条款，先排除账期延长。',
  inventory: '期末存货相对收入上升。查库龄、减值与期后销售，核对是否季节性备货。',
  divergence: '净利润增长、经营现金流下降。核对营运资本占用与非现金损益。'
};
let current;
const checks = () => [...document.querySelectorAll('#rows input:not(:disabled)')];

function scenario() {
  const d = current,
    input = $('limit'),
    n = input.valueAsNumber;
  const value = d.base - checks().filter(x => x.checked).reduce((s, x) => s + Number(x.value), 0);
  if (!input.validity.valid || !Number.isSafeInteger(n)) {
    txt('threshold', '请输入有效的整数门槛');
    txt('next', '请完成门槛输入。');
    txt('projection', money(value));
    $('scale').hidden = true;
    return;
  }
  put('projection', money(value) + ' ' + tag(value >= n ? '达到门槛' : '低于门槛', value >= n));
  const lo = Math.min(0, d.stress, n),
    span = Math.max(1, Math.max(d.base, n, 0) - lo);
  $('scale').hidden = false;
  $('scale').querySelector('b').style.width = (value - lo) * 100 / span + '%';
  $('scale').querySelector('i').style.left = (n - lo) * 100 / span + '%';
  let total = d.base,
    ids = [];
  const qs = d.rows.filter(r => r.unresolved).sort((a, b) => b.exposure - a.exposure || (a.id < b.id ? -1 : 1));
  for (const r of qs) {
    if (total < n) break;
    total -= r.exposure;
    ids.push(r.id)
  }
  const msg = d.base < n ? '报表起点已经低于门槛。' : total >= n ? '全部未决项移出后仍达到门槛。' :
    '从报表起点算，至少移出 ' + ids.length + ' 笔会跌破门槛。一组例子为 ' + ids.join(' + ') + '。';
  txt('threshold', '当前差额 ' + signed(value - n) + '。' + msg);
  if (d.base < n || d.stress >= n) {
    txt('next', '仅就这条门槛，继续核实验收不会改变当前结论。其他风险仍需评估。');
    return;
  }
  const cue = ['两个方向都需再核其他订单', '确认保留即可确定达标', '确认移出即可确定未达标', '核实这一笔即可判定是否达标'];
  const result = qs.filter(r => r.exposure).map((r, i) => {
    const min = d.stress + r.exposure,
      max = d.base - r.exposure;
    const what = Number(min >= n) + 2 * Number(max < n);
    const title = tag(r.id + ' · ' + cue[what], what > 0);
    return title + (i === 0 ? '<div>若保留，最低 ' + money(min) + '。若移出，最高 ' + money(max) + '。' + cut[r.cutoff][1] +
      '</div>' : '');
  });
  put('next', result.join('<br>'));
}

function display(d) {
  if (!current) $('limit').value = d.floor;
  current = d;
  const s = d.screen;
  txt('badge', (raw.synthetic ? '虚构教学样本' : '本地输入') + '　/　' + d.name + '　/　' + d.unit);
  txt('context', d.start + ' 至 ' + d.end + '　·　抽查 ' + d.rows.length + ' 笔，合计 ' + money(s.sample) + ' ' + d.unit +
    '，覆盖当期收入 ' + (100 * s.sample / s.current.revenue).toFixed(1) + '%。不外推到未抽查部分。');
  txt('u', ' / ' + d.unit);
  stats('kpis', [
    ['报表营业利润', money(d.base), '压力测试起点'],
    ['未决毛利敞口', money(d.base - d.stress), '仅计入未决样本，每笔一次'],
    ['全部移出后', money(d.stress), '仅为假设，尚未认定错报']
  ]);
  put('rows', d.rows.map(r => {
    const facts = r.documents.map(x => '<div>' + e(x.ref) + ' · ' + source[x.source] + ' ' + money(x.amount) +
      '<br>发生 ' + x.occurred + '　取得 ' + x.known + '</div>').join('');
    const note = ['overdue', 'difference'].includes(r.cash) ? ' 另查流水、对账单、折让及核销。' : '';
    return '<div class="order"><div class="orderHead"><label><input type="checkbox" value="' + r.exposure +
      '" ' + (r.unresolved ? 'checked' : 'disabled') + '>订单 ' + r.id + '</label><b>' +
      (r.unresolved ? '移出影响 ' + signed(-r.exposure) : '不纳入移出试算') + '</b></div><div class="sub">' + tag(cut[r
        .cutoff][0], r.cutoff === 'supported') +
      tag(pay[r.cash], !note) + '<br>收入 ' + money(r.sales) + '　成本 ' + money(r.cost) + (r.unresolved ?
        '　单独移出后 ' + money(r.alone) : '') + '</div>' +
      '<details><summary>核对证据与备选解释（' + r.documents.length + '）</summary><div>入账 ' + r.booked + '　到期 ' + r
      .due + '</div>' + facts + '<div>' + cut[r.cutoff][1] + note + '</div></details></div>';
  }).join(''));
  $('rows').onchange = scenario;
  $('limit').oninput = scenario;
  $('all').onclick = () => {
    checks().forEach(x => x.checked = true);
    scenario()
  };
  $('clear').onclick = () => {
    checks().forEach(x => x.checked = false);
    scenario()
  };
  const fields = {
    revenue: '营业收入',
    receivables: '期末应收',
    inventory: '期末存货',
    profit: '净利润',
    cfo: '经营现金流'
  };
  put('contextStats', '<div class="lanes">' + Object.entries(fields).map(([k, v]) => '<div>' + v + '<strong>' +
    money(s.current[k]) + '</strong><small>上期 ' + money(s.prior[k]) + '</small></div>').join('') + '</div>');
  put('flags', '净利润减经营现金流为 ' + money(s.gap) + '。' + (s.flags.length ? s.flags.map(k => '<p>' + flag[k] + '</p>')
    .join('') : '三项初筛均未触发，不能推断没有其他风险。'));
  scenario();
}
if (raw.order) {
  const snapshots = [...raw.history, raw.order];
  for (const d of snapshots) $('asof').add(new Option(d.asof, d.asof));
  $('asof').value = snapshots.some(x => x.asof === '2026-01-15') ? '2026-01-15' : raw.order.asof;
  $('asof').onchange = () => display(snapshots[$('asof').selectedIndex]);
  $('asof').onchange();
} else {
  $('orders').hidden = true;
  tab(false)
}

const names = {
  BJs: 'BJ’s',
  Costco: 'Costco',
  Dillards: 'Dillard’s',
  DollarGeneral: 'Dollar General',
  Nordstrom: 'Nordstrom'
};
const labels = ['存货贡献', '应付贡献', '购建支出'];
const scenarioName = i => i === 0 ? '实际' : labels.filter((_, j) => i & (1 << j)).map(x => x.slice(0, 2)).join(
' + ');

function annual() {
  const p = raw.retail[$('period').selectedIndex];
  const a = p.old,
    b = p.now,
    x = a.cfo - a.capex,
    y = b.cfo - b.capex;
  stats('cashstats', [
    ['FY' + a.fy + ' 现金净额', money(x / 1000), a.weeks + ' 周'],
    ['FY' + b.fy + ' 现金净额', money(y / 1000), b.weeks + ' 周'],
    ['实际同比变化', signed(p.values[0] / 1000), '百万美元']
  ]);
  put('switches', labels.map((v, i) => line('<label><input type="checkbox" value="' + (1 << i) + '">' + v +
    '</label>', '贡献 ' + signed(p.parts[i] / 1000))).join(''));

  function update() {
    const mask = [...document.querySelectorAll('#switches input:checked')].reduce((n, x) => n + Number(x.value), 0);
    const v = p.values[mask];
    const desc = v === 0 ? '试算持平' : p.values[0] === 0 ? '实际持平' : p.flips.includes(mask) ? '方向翻转' : '方向不变';
    put('sensitivity', '试算同比变化<strong class="stat">' + signed(v / 1000) + '</strong>' + desc + '。' + (p.minimum ?
      '至少替换 ' + p.minimum + ' 项会翻转。' : '八种情景未见严格异号。'));
    put('eight', p.values.map((n, i) => line(scenarioName(i) + (p.flips.includes(i) ? ' ' + tag('翻转') : ''), signed(
      n / 1000), mask === i ? 'chosen' : '')).join(''));
  }
  $('switches').onchange = update;
  update();
  let notes = [];
  if (a.weeks !== b.weeks) notes.push('周数不同。每周净额约 ' + money(x / a.weeks / 1000) + ' → ' + money(y / b.weeks /
    1000) + '。' + (p.weekly_flip ? '周均和年度变化方向相反。' : '') + '周均未消除季节性。');
  if (b.combined) notes.push('应付含其他经营负债，购建含软件。');
  if (b.company === 'BJs') notes.push('购建支出已扣处置。');
  if (b.company === 'Nordstrom' && b.fy >= 2023) notes.push('留意加拿大业务退出导致的合并范围变化。');
  txt('scope', notes.join(' '));
  put('sources', [a, b].map(r => line('<a rel="noreferrer" target="_blank" href="' + e(r.url) + '">FY' + r.fy +
    ' · 10-K 第 ' + e(r.page) + ' 页 ↗</a><br>期末 ' + r.end + ' · 披露 ' + r.filed,
    money(r.cfo / 1000) + ' − ' + money(r.capex / 1000))).join(''));
}
if (raw.retail.length) {
  for (const p of raw.retail) $('period').add(new Option(names[p.now.company] + '　FY' + p.old.fy + ' → FY' + p.now
    .fy));
  $('period').selectedIndex = Math.max(0, raw.retail.findIndex(p => p.now.company === 'Costco' && p.now.fy ===
    2025));
  $('period').onchange = annual;
  annual();
  const n = raw.retail.filter(p => p.flips.length).length;
  txt('summary', raw.retail.length + ' 组年度比较中有 ' + n +
  ' 组可翻转。假设之间可能联动，翻转只反映算术敏感性。须另查金额重要性和实际经营条件。不能由此预测下期现金或认定舞弊。');
} else {
  $('cashbody').hidden = true;
  $('period').disabled = true;
  txt('summary', '截至所选日期暂无连续两年报表。')
}
