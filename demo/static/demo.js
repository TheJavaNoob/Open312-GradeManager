'use strict';
const $ = id => document.getElementById(id);
const state = {meta: null, exam: null, sort: 'number', descending: false, resultRevision: 0, chartRevision: 0, cache: new Map()};
const colors = ['#386650', '#b17d35', '#657dc0'];
const escapeHTML = value => String(value).replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
const fmt = value => value == null ? '—' : Number(value).toLocaleString('en-US', {maximumFractionDigits: 1});
const mode = () => $('score-mode').value;
const showError = error => { $('app-error').textContent = error.message || 'Something went wrong. Please reload the page.'; $('app-error').hidden = false; };
const safely = callback => (...args) => Promise.resolve().then(() => callback(...args)).catch(showError);
async function api(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(typeof payload.detail === 'string' ? payload.detail : `Unable to load this sample (${response.status}). Please try again.`);
  }
  return response;
}
async function sampleExam(id, scoreMode = mode()) {
  const key = `${id}:${scoreMode}`;
  if (!state.cache.has(key)) state.cache.set(key, (await api(`/api/demo/exams/${id}?mode=${scoreMode}`)).json());
  return state.cache.get(key);
}
function option(value, text) { const node = document.createElement('option'); node.value = value; node.textContent = text; return node; }
function switchView(view, updateHash = true) {
  if (!['results', 'progress', 'export'].includes(view)) view = 'results';
  document.querySelectorAll('.view').forEach(node => { node.hidden = node.id !== `view-${view}`; });
  document.querySelectorAll('[data-view]').forEach(node => {
    node.classList.toggle('active', node.dataset.view === view);
    if (node.dataset.view === view) node.setAttribute('aria-current', 'page'); else node.removeAttribute('aria-current');
  });
  if (updateHash) history.replaceState(null, '', `#${view}`);
}
function updateReportMode() { $('report-mode').textContent = `Score mode: ${mode() === 'raw' ? 'Raw scores' : 'Converted scores'}. Change this using the selector above.`; }
async function loadResults() {
  const revision = ++state.resultRevision;
  $('results-table').setAttribute('aria-busy', 'true');
  const exam = await sampleExam($('exam-select').value);
  if (revision !== state.resultRevision) return;
  state.exam = exam;
  $('results-table').setAttribute('aria-busy', 'false');
  renderResults();
}
function filteredRows() {
  const query = $('student-search').value.toLowerCase().trim();
  return state.exam.rows.filter(row => (!$('class-filter').value || row.class_id === Number($('class-filter').value)) && (!$('track-filter').value || row.track === $('track-filter').value) && (!$('combo-filter').value || row.combination === $('combo-filter').value) && (!query || row.name.toLowerCase().includes(query) || row.number.includes(query)));
}
function renderResults() {
  if (!state.exam) return;
  const rows = filteredRows();
  rows.sort((a, b) => {
    const aValue = a[state.sort], bValue = b[state.sort];
    if (aValue == null) return bValue == null ? 0 : 1;
    if (bValue == null) return -1;
    const order = typeof aValue === 'string' ? aValue.localeCompare(bValue) : aValue - bValue;
    return (state.descending ? -order : order) || a.number.localeCompare(b.number);
  });
  const sortButton = (key, label) => `<button type="button" data-sort="${key}">${label}${state.sort === key ? (state.descending ? ' ↓' : ' ↑') : ' ↕'}</button>`;
  const heading = (key, label, title = '') => `<th scope="col"${title ? ` title="${title}"` : ''}${state.sort === key ? ` aria-sort="${state.descending ? 'descending' : 'ascending'}"` : ''}>${sortButton(key, label)}</th>`;
  $('results-head').innerHTML = `<tr>${heading('name','Student')}${heading('class_id','Class')}<th scope="col" title="Physics or History track">Track</th><th scope="col" title="Three elective subject codes">Combo</th>${state.meta.subjects.map(subject => `<th scope="col"><abbr title="${subject.name} — maximum ${subject.maximum}">${subject.code}</abbr></th>`).join('')}${heading('total','Total / 750')}${heading('rank','Track #','Total rank within Physics or History')}${heading('class_rank','Class #','Total rank within class')}</tr>`;
  $('results-body').innerHTML = rows.map(row => `<tr><td><button type="button" class="student-link" data-student="${row.id}">${escapeHTML(row.name)}</button>${row.absent ? '<span class="absence" title="One selected subject is absent">Absent</span>' : ''}<span class="student-id">${row.number}</span></td><td>${row.class_id}</td><td>${row.track}</td><td><span class="combo">${row.combination}</span></td>${state.meta.subjects.map(subject => `<td title="${row.scores[subject.key] == null ? ((row.combination.includes(subject.code) || ['C','M','E'].includes(subject.code)) ? 'Absent' : 'Not selected') : `${subject.name}: ${fmt(row.scores[subject.key])}; raw: ${fmt(row.originals[subject.key])}`}">${fmt(row.scores[subject.key])}</td>`).join('')}<td class="total">${fmt(row.total)}</td><td>${fmt(row.rank)}</td><td>${fmt(row.class_rank)}</td></tr>`).join('');
  $('result-count').textContent = `${rows.length} of 120 students · ${state.exam.name}`;
  $('empty-results').hidden = rows.length !== 0;
  document.querySelectorAll('[data-sort]').forEach(button => button.addEventListener('click', () => {
    const key = button.dataset.sort;
    state.descending = state.sort === key ? !state.descending : key === 'total';
    state.sort = key;
    renderResults();
  }));
  document.querySelectorAll('[data-student]').forEach(button => button.addEventListener('click', safely(async () => {
    $('student-1').value = button.dataset.student;
    $('student-2').value = ''; $('student-3').value = '';
    $('chart-type').value = 'line'; $('trend-subject').value = 'total'; $('trend-metric').value = 'score';
    switchView('progress');
    $('workspace').scrollIntoView({behavior: 'smooth'});
    await loadChart();
  })));
}
const svgNS = 'http://www.w3.org/2000/svg';
function svgNode(name, attributes = {}, text = '') {
  const node = document.createElementNS(svgNS, name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (text) node.textContent = text;
  return node;
}
function newChart(label, radar = false) {
  const svg = svgNode('svg', {viewBox:radar ? '230 0 440 330' : '0 0 900 330', class:radar ? 'radar-chart' : 'line-chart', role:'img', 'aria-label':label});
  svg.append(svgNode('title', {}, label));
  $('chart').replaceChildren(svg);
  $('chart').setAttribute('aria-label', label);
  return svg;
}
function legend(series) { $('chart-legend').innerHTML = series.map((student, index) => `<span><i style="background:${colors[index]}"></i>${escapeHTML(student.name)} <small>(${student.track})</small></span>`).join(''); }
function lineChart(series, subject, metric) {
  const isRank = metric === 'rank';
  const descriptor = state.meta.subjects.find(item => item.key === subject);
  const label = subject === 'total' ? 'Six-subject total' : descriptor.name;
  const values = series.flatMap(item => item.values).filter(value => value != null);
  const limit = isRank ? (subject === 'total' ? 60 : Math.max(10, Math.ceil(Math.max(...values, 1) / 10) * 10)) : subject === 'total' ? 750 : descriptor.maximum;
  const svg = newChart(`${label} ${isRank ? 'rank' : 'score'} over four exams`);
  const x = index => 72 + index * 248;
  const y = value => isRank ? 30 + (value - 1) / Math.max(1, limit - 1) * 235 : 265 - value / limit * 235;
  for (let index = 0; index <= 5; index++) {
    const tick = isRank ? Math.round(1 + (limit - 1) * index / 5) : limit * index / 5;
    const yy = y(tick);
    svg.append(svgNode('line', {x1:72, x2:816, y1:yy, y2:yy, stroke:'#e5eadf', 'stroke-dasharray':'3 4'}));
    svg.append(svgNode('text', {x:56, y:yy + 4, 'text-anchor':'end'}, fmt(tick)));
  }
  state.meta.exams.forEach((exam, index) => svg.append(svgNode('text', {x:x(index), y:295, 'text-anchor':'middle'}, new Date(exam.date + 'T00:00:00').toLocaleDateString('en-US', {month:'short', day:'numeric'}))));
  series.forEach((student, index) => {
    let segment = [];
    const flush = () => { if (segment.length) svg.append(svgNode('polyline', {points:segment.join(' '), fill:'none', stroke:colors[index], 'stroke-width':2.8, 'stroke-linejoin':'round'})); segment = []; };
    student.values.forEach((value, examIndex) => {
      if (value == null) { flush(); return; }
      segment.push(`${x(examIndex)},${y(value)}`);
    });
    flush();
    student.values.forEach((value, examIndex) => {
      if (value == null) return;
      const circle = svgNode('circle', {cx:x(examIndex), cy:y(value), r:5, fill:colors[index], stroke:'#fff', 'stroke-width':2, tabindex:0});
      circle.append(svgNode('title', {}, `${student.name} · ${state.meta.exams[examIndex].name}: ${fmt(value)}`));
      svg.append(circle);
    });
  });
  $('chart-title').textContent = `${label} · ${isRank ? 'rank' : 'score'} progress`;
  $('chart-note').textContent = isRank ? 'A lower rank is better; #1 is at the top' : `Maximum ${limit} points`;
  $('chart-caption').textContent = `Gaps indicate an absent or unselected subject. ${subject === 'total' ? 'Total ranks compare students within the same track.' : 'Subject ranks compare all students taking that subject.'} ${mode() === 'converted' ? 'Converted-score mode.' : 'Raw-score mode.'}`;
  legend(series);
  $('chart-data').innerHTML = `<table><caption class="sr-only">${label} trend data</caption><thead><tr><th scope="col">Student</th>${state.meta.exams.map(exam => `<th scope="col">${exam.name}</th>`).join('')}</tr></thead><tbody>${series.map(student => `<tr><th scope="row">${escapeHTML(student.name)}</th>${student.values.map(value => `<td>${fmt(value)}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
}
function radarChart(row, exam) {
  const subjects = state.meta.subjects.filter(subject => ['C','M','E'].includes(subject.code) || row.combination.includes(subject.code));
  const svg = newChart(`${row.name}: six-subject profile in ${exam.name}`, true);
  const point = (index, fraction) => {
    const angle = -Math.PI / 2 + index * Math.PI * 2 / 6;
    return [450 + Math.cos(angle) * 118 * fraction, 160 + Math.sin(angle) * 118 * fraction];
  };
  [0.25, 0.5, 0.75, 1].forEach(fraction => svg.append(svgNode('polygon', {points:subjects.map((_, index) => point(index, fraction).join(',')).join(' '), fill:'none', stroke:'#dce4d6'})));
  subjects.forEach((subject, index) => {
    const tip = point(index, 1), label = point(index, 1.25);
    svg.append(svgNode('line', {x1:450, y1:160, x2:tip[0], y2:tip[1], stroke:'#e5eadf'}));
    svg.append(svgNode('text', {x:label[0], y:label[1] + 4, 'text-anchor':'middle'}, `${subject.code} · ${subject.name}`));
  });
  const complete = subjects.every(subject => row.scores[subject.key] != null);
  if (complete) svg.append(svgNode('polygon', {points:subjects.map((subject, index) => point(index, row.scores[subject.key] / subject.maximum).join(',')).join(' '), fill:'#386650', 'fill-opacity':0.13, stroke:colors[0], 'stroke-width':2.5}));
  subjects.forEach((subject, index) => {
    if (row.scores[subject.key] == null) return;
    const location = point(index, row.scores[subject.key] / subject.maximum);
    const circle = svgNode('circle', {cx:location[0], cy:location[1], r:4, fill:colors[0], tabindex:0});
    circle.append(svgNode('title', {}, `${subject.name}: ${fmt(row.scores[subject.key])} / ${subject.maximum}`)); svg.append(circle);
  });
  $('chart-title').textContent = `${row.name} · subject profile`;
  $('chart-note').textContent = exam.name;
  $('chart-caption').textContent = `First selected student, latest exam. Axes show percentages of each subject's maximum (outer ring = 100%). ${mode() === 'converted' ? 'Converted' : 'Raw'} scores. ${complete ? '' : 'The polygon is omitted because a selected score is absent.'}`;
  legend([row]);
  $('chart-data').innerHTML = `<table><thead><tr><th scope="col">Subject</th><th scope="col">Score</th><th scope="col">Maximum</th><th scope="col">% of maximum</th></tr></thead><tbody>${subjects.map(subject => `<tr><th scope="row">${subject.code} · ${subject.name}</th><td>${fmt(row.scores[subject.key])}</td><td>${subject.maximum}</td><td>${row.scores[subject.key] == null ? '—' : fmt(row.scores[subject.key] / subject.maximum * 100)}</td></tr>`).join('')}</tbody></table>`;
}
async function loadChart() {
  const revision = ++state.chartRevision;
  const ids = [...new Set([1,2,3].map(index => $(`student-${index}`).value).filter(Boolean))];
  const radar = $('chart-type').value === 'radar';
  $('trend-subject').disabled = radar; $('trend-metric').disabled = radar;
  $('student-2').disabled = radar; $('student-3').disabled = radar;
  if (radar) {
    const exam = await sampleExam(state.meta.exams.at(-1).id);
    if (revision !== state.chartRevision) return;
    radarChart(exam.rows.find(row => row.id === Number(ids[0])), exam);
  } else {
    const subject = $('trend-subject').value, metric = $('trend-metric').value;
    const parameters = new URLSearchParams({students:ids.join(','), subject, metric, mode:mode()});
    const payload = await (await api(`/api/demo/trends?${parameters}`)).json();
    if (revision !== state.chartRevision) return;
    lineChart(payload.series, subject, metric);
  }
}
async function downloadReport(event) {
  event.preventDefault();
  const button = $('download-report');
  button.disabled = true; button.textContent = 'Generating workbook…'; $('download-status').textContent = 'Preparing your English Excel report…';
  try {
    const response = await api('/api/demo/report', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({exam_id:Number($('report-exam').value), mode:mode(), include_summary:$('include-summary').checked, include_trends:$('include-trends').checked})});
    const blob = await response.blob();
    const url = URL.createObjectURL(blob), link = document.createElement('a');
    link.href = url; link.download = response.headers.get('Content-Disposition')?.match(/filename="([^"]+)"/)?.[1] || 'Open312-report.xlsx';
    document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 60000);
    $('download-status').textContent = 'Report generated. Your download should begin shortly.';
  } catch (error) { $('download-status').textContent = error.message; }
  finally { button.disabled = false; button.textContent = 'Download Excel report ↓'; }
}
async function init() {
  state.meta = await (await api('/api/demo/catalog')).json();
  for (const exam of state.meta.exams) {
    $('exam-select').append(option(exam.id, exam.name)); $('report-exam').append(option(exam.id, exam.name));
  }
  $('exam-select').value = state.meta.exams.at(-1).id; $('report-exam').value = state.meta.exams.at(-1).id;
  for (let index = 1; index <= 4; index++) $('class-filter').append(option(index, `Class ${index}`));
  [...new Set(state.meta.students.map(student => student.combination))].sort().forEach(combo => $('combo-filter').append(option(combo, combo)));
  for (let index = 1; index <= 3; index++) {
    const select = $(`student-${index}`);
    if (index > 1) select.append(option('', 'None'));
    for (const student of state.meta.students) select.append(option(student.id, `${student.name} · ${student.combination}`));
    select.value = state.meta.students.find(student => student.name === state.meta.featured[index - 1].name).id;
  }
  state.meta.subjects.forEach(subject => $('trend-subject').append(option(subject.key, `${subject.code} · ${subject.name}`)));
  $('subject-key').innerHTML = state.meta.subjects.map(subject => `<span><b>${subject.code}</b>${subject.name}</span>`).join('');
  $('story-cards').innerHTML = state.meta.featured.map((story, index) => `<button type="button" class="story-card" data-story="${index}"><span class="eyebrow">${story.label} ↗</span><strong>${story.name}</strong><p>${story.description}</p></button>`).join('');
  document.querySelectorAll('[data-story]').forEach(button => button.addEventListener('click', safely(async () => {
    const index = Number(button.dataset.story);
    $('student-1').value = state.meta.students.find(student => student.name === state.meta.featured[index].name).id;
    $('student-2').value = ''; $('student-3').value = '';
    $('chart-type').value = index === 2 ? 'radar' : 'line'; $('trend-subject').value = 'total'; $('trend-metric').value = 'score';
    await loadChart();
  })));
  document.querySelectorAll('[data-view]').forEach(button => button.addEventListener('click', () => switchView(button.dataset.view)));
  window.addEventListener('hashchange', () => switchView(location.hash.slice(1), false));
  $('exam-select').addEventListener('change', safely(async () => { $('report-exam').value = $('exam-select').value; await loadResults(); }));
  for (const id of ['class-filter','track-filter','combo-filter']) $(id).addEventListener('change', renderResults);
  $('student-search').addEventListener('input', renderResults);
  $('reset-filters').addEventListener('click', () => { ['class-filter','track-filter','combo-filter','student-search'].forEach(id => { $(id).value = ''; }); state.sort = 'number'; state.descending = false; renderResults(); });
  $('score-mode').addEventListener('change', safely(async () => { updateReportMode(); await Promise.all([loadResults(), loadChart()]); }));
  ['student-1','student-2','student-3','chart-type','trend-subject','trend-metric'].forEach(id => $(id).addEventListener('change', safely(loadChart)));
  $('report-form').addEventListener('submit', downloadReport);
  updateReportMode();
  await Promise.all([loadResults(), loadChart()]);
  $('app-status').hidden = true; $('demo-content').hidden = false;
  switchView(location.hash.slice(1), false);
}
init().catch(error => { $('app-status').hidden = true; showError(error); });
