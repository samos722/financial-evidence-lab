// Same comparison rows drive the matrix, record detail and all review thresholds.
(() => {
  const h = raw.replay;
  if (!h) {
    $('historical').hidden = true;
    return;
  }
  if (raw.replay_only) {
    $('orders').hidden = true;
    $('cash').hidden = true;
    $('historical').textContent = '历史首报复核';
  }
  if (raw.replay_only || h.events.length) tab('historical');
  const all = h.comparisons;
  if (!all.length) {
    $('hy').disabled = true;
    $('paired').hidden = true;
    $('empty-year').hidden = false;
    return;
  }
  const years = [...new Set(all.map(r => r.fy))].sort().reverse();
  for (const y of years) $('hy').add(new Option('FY' + (y - 1) + ' → FY' + y, y));
  let threshold = 2;
  let selected;
  const labels = {
    revenue: '收入',
    receivables: '期末应收',
    inventory: '期末存货',
    profit: '合并净利润',
    cfo: '经营现金流'
  };

  function details(r) {
    const a = r.prior,
      b = r.current;
    const figures = Object.entries(labels).map(([k, label]) =>
      '<div class="origin"><span>' + label + '</span><span>' + money(a[k]) + '</span><span>' + money(b[k]) +
      '</span></div>');
    const sources = [a, b].map(t => '<a target="_blank" rel="noreferrer" href="' + e(t.url) + '">' + t.filed +
      ' 申报 ↗</a>');
    const tips = r.question ? [r.question] : [];
    if (r.flags.includes('receivables')) tips.push('核对应收账龄、付款条件和期后回款。');
    if (r.flags.includes('inventory')) tips.push('按库龄核查备货、动销与减值。');
    if (r.flags.includes('divergence')) tips.push('从净利润逐行核对经营现金流调节项。');
    if (!r.flags.length) tips.push('三项未触发，仍需考虑单笔年末交易。');
    const duration = a.days !== b.days ? '两期分别为 ' + a.days + ' 和 ' + b.days + ' 天，未折算。' : '';
    put('filing-diff', '<small>' + e(r.group) + '　/　千美元</small><h2>' + e(r.name) + '</h2>' +
      '<div class="origin"><span>原报当期列</span><b>FY' + (r.fy - 1) + '</b><b>FY' + r.fy + '</b></div>' +
      figures.join('') + '<div class="records">' + sources.join('') + '</div>' +
      '<p>期末 ' + a.end + ' → ' + b.end + '。' + duration + '</p>' +
      (r.context ? '<h3>当年已有的背景</h3><p>' + e(r.context) + '</p>' : '') +
      '<h3>教学追问 · 事后拟定</h3><p>' + tips.join('') + '</p>');
  }

  function draw() {
    const year = Number($('hy').value);
    const rows = all.filter(r => r.fy === year);
    const taking = t => rows.filter(r => r.flags.length >= t);
    const picked = taking(threshold);
    const choice = rows.find(x => x.company === selected) || rows[0];
    selected = choice.company;
    put('gates', [1, 2, 3].map(t => {
      const n = taking(t).length;
      return '<button aria-pressed="' + (threshold === t) + '" data-count="' + t + '">至少 ' + t +
        ' 项<span class="count">' +
        n + ' / ' + rows.length + ' 家</span><span class="meter"><b style="width:' + n * 100 / rows.length +
        '%"></b></span></button>';
    }).join(''));
    txt('workload', picked.length ? '本轮复核 ' + picked.map(r => r.company).join('、') + '。' : '没有企业达到当前门槛。');
    const cell = (h, text) => '<b class="' + (h ? 'hit' : '') + '">' + text + '</b>';
    put('matrix', rows.map(r => {
      const n = r.flags.length;
      return '<button aria-pressed="' + (r === choice) + '" class="hrow" data-firm="' + r.company +
        '"><span class="firm">' +
        r.company + '<small>' + e(r.group) + '</small></span>' +
        cell(r.flags.includes('receivables'), signed(r.change.receivables)) +
        cell(r.flags.includes('inventory'), signed(r.change.inventory)) +
        cell(r.flags.includes('divergence'), r.flags.includes('divergence') ? '是' : '否') +
        '<b class="' + (n >= threshold ? 'queued' : '') + '">' + n + '</b></button>';
    }).join(''));
    details(choice);
  }
  $('hy').onchange = draw;
  $('gates').onclick = ev => {
    const b = ev.target.closest('button');
    if (b) {
      threshold = Number(b.dataset.count);
      draw();
      $('gates').children[threshold - 1].focus({
        preventScroll: true
      })
    }
  };
  $('matrix').onclick = ev => {
    const b = ev.target.closest('button');
    if (b) {
      selected = b.dataset.firm;
      draw();
      $('matrix').querySelector('[aria-pressed=true]').focus({
        preventScroll: true
      })
    }
  };
  draw();
  if (h.events.length) {
    $('later-card').hidden = false;
    $('reveal').onclick = () => {
      const show = $('outcome').hidden;
      $('outcome').hidden = !show;
      $('reveal').setAttribute('aria-expanded', String(show));
      txt('reveal', show ? '收起材料' : '查看独立材料');
      put('outcome', show ? h.events.map(x => '<div><a href="' + e(x.url) +
          '" target="_blank" rel="noreferrer">' +
          x.date + ' · ' + e(x.company) + ' · ' + e(x.kind) + ' ↗</a><p>' + e(x.text) + '</p></div>').join(
        '') : '');
    };
  }
})();
