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
  if (!['overview','exams','exam','progress','export'].includes(view)) view = 'overview';
  document.querySelectorAll('.view').forEach(node => { node.hidden = node.id !== `view-${view}`; });
  document.querySelectorAll('[data-view]').forEach(node => {
    const active = node.dataset.view === (view === 'exam' ? 'exams' : view);
    node.classList.toggle('active', active);
    if (active) node.setAttribute('aria-current', 'page'); else node.removeAttribute('aria-current');
  });
  $('legacy-mode').hidden = !['progress','export'].includes(view);
  if (updateHash) history.replaceState(null, '', `#${view}`);
  window.dispatchEvent(new CustomEvent('demo:view-change', {detail:view}));
}
function updateReportMode() { $('report-mode').textContent = `Score mode: ${mode() === 'raw' ? 'Raw scores' : 'Converted scores'}. Change this using the selector above.`; }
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

const sampleState = {meta:null, current:null, stage:'calculated', table:null, list:null, revision:0, selectedStudent:null};
function viewButton(cell) {
  const button = document.createElement('button');
  button.type = 'button'; button.className = 'table-button'; button.textContent = 'View';
  button.addEventListener('click', safely(event => { event.stopPropagation(); return showSample(cell.getRow().getData().id); }));
  return button;
}
function renderExamList() {
  if (sampleState.list) { sampleState.list.redraw(true); return; }
  sampleState.list = new Tabulator('#exams-table', {
    data:sampleState.meta.exams, layout:'fitColumns', placeholder:'No sample exams',
    columnDefaults:{vertAlign:'middle'}, initialSort:[{column:'date',dir:'asc'}],
    rowFormatter:row => {
      const element = row.getElement();
      element.tabIndex = 0;
      element.title = `Open ${row.getData().name}`;
      element.onkeydown = safely(event => {
        if (event.target === element && ['Enter',' '].includes(event.key)) {
          event.preventDefault(); return showSample(row.getData().id);
        }
      });
    },
    columns:[
      {title:'Exam name',field:'name',minWidth:220,widthGrow:2},
      {title:'Date',field:'date',width:115},
      {title:'Grade',field:'grade',width:90},
      {title:'Subjects',field:'subjects',width:125},
      {title:'Exam type',field:'type',width:190},
      {title:'Actions',field:'id',width:110,headerSort:false,formatter:viewButton},
    ],
  });
  sampleState.list.on('rowClick', safely((event, row) => {
    if (!event.target.closest('button,a')) return showSample(row.getData().id);
  }));
}
function decorateColumns(columns) {
  return columns.map(column => {
    const decorated = {...column};
    if (column.columns) decorated.columns = decorateColumns(column.columns);
    else if (column.field.includes(':')) {
      decorated.sorter = 'number'; decorated.hozAlign = 'right'; decorated.sorterParams = {alignEmptyValues:'bottom'};
      decorated.formatter = cell => fmt(cell.getValue());
      if (column.field.endsWith(':normalized_score')) {
        decorated.formatter = cell => {
          if (cell.getValue() == null) return '—';
          const button = document.createElement('button');
          button.type = 'button'; button.className = 'converted-value'; button.textContent = fmt(cell.getValue());
          button.title = 'Show the raw score to converted score calculation';
          button.addEventListener('click', event => { event.stopPropagation(); showConversion(cell.getRow().getData(), column.field.split(':')[0]); });
          return button;
        };
      }
    }
    return decorated;
  });
}
function showConversion(row, subjectKey) {
  if (sampleState.stage !== 'calculated') return;
  sampleState.selectedStudent = row.id;
  const conversions = subjectKey ? [[subjectKey, row._conversion[subjectKey]]] : Object.entries(row._conversion);
  const details = conversions.map(([key, value]) => {
    const subject = sampleState.meta.subjects.find(subject => subject.key === key);
    return `${subject.name}: <strong>${fmt(value.raw)}</strong> raw → percentile ${fmt(value.percentile)}% (${value.candidates} scores) → <strong>${fmt(value.converted)}</strong> converted`;
  });
  if (!details.length) details.push('Raw scores are used directly; no elective conversion applies.');
  if (row._needs_review) details.push('Incomplete subject choices need review; totals are withheld.');
  $('conversion-detail').innerHTML = `<strong>${escapeHTML(row.name)}</strong> · ${details.join(' · ')}`;
  $('conversion-detail').hidden = false;
  sampleState.table.getRows().forEach(item => item.getElement().classList.toggle('student-selected', item.getData().id === row.id));
  $('conversion-detail').scrollIntoView({behavior:'smooth', block:'nearest'});
}
function resetConversion() {
  sampleState.selectedStudent = null;
  $('conversion-detail').hidden = sampleState.stage !== 'calculated';
  $('conversion-detail').textContent = 'Click a student row to inspect its score calculation. A dash means an absent or unselected score; pink rows need review. Scroll horizontally for more subjects and totals.';
  sampleState.table?.getRows().forEach(row => row.getElement().classList.remove('student-selected'));
}
function processingText(sample) {
  const info = sample.processing;
  if (sample.stage === 'imported') return `${info.students} rows loaded from the input workbook. ${info.provided ? 'Subject combinations are supplied in the file.' : 'The input has no subject-combination column.'} No converted scores, totals or ranks appear in this stage.`;
  const matching = `${info.matched} students matched by name · ${info.new_students} new students · ${info.changed_numbers} student numbers changed · ${info.changed_classes} students changed class.`;
  const choices = info.selected ? (info.provided ? 'Subject combinations read from the file.' : `${info.inferred} combinations inferred · ${info.needs_review} ${info.needs_review === 1 ? 'row needs' : 'rows need'} review.`) : 'No subject combination is inferred for this exam type.';
  if (sample.stage === 'recognized') return `${matching} ${choices}`;
  return info.selected ? `${choices} Converted scores and track rankings are ready.` : 'Calculated: raw totals and cohort rankings.';
}
function filterSampleTable() {
  if (!sampleState.table || !sampleState.current) return;
  resetConversion();
  const search = $('student-search').value.trim().toLowerCase();
  const classId = $('class-filter').value;
  const track = $('track-filter').disabled ? '' : $('track-filter').value;
  const combo = $('combo-filter').disabled ? '' : $('combo-filter').value;
  sampleState.table.setFilter(row =>
    (!classId || row.class_id === Number(classId)) &&
    (!track || (track === 'Physics' ? row.subject_combination.startsWith('F') : row.subject_combination.startsWith('H'))) &&
    (!combo || (combo === '__review__' ? row._needs_review : row.subject_combination === combo)) &&
    (!search || row.name.toLowerCase().includes(search) || row.student_number.includes(search))
  );
}
function renderSample(sample, sameExam) {
  const info = sample.processing;
  $('exam-title').textContent = sample.exam.name;
  $('exam-date').textContent = sample.exam.date;
  $('exam-table').dataset.stage = sample.stage;
  const scoringRule = info.selected ? 'Chemistry, Biology, Politics and Geography use percentile-based converted scores. Six-subject totals are ranked within Physics or History tracks.' : '';
  $('exam-rules').textContent = [sample.exam.description, scoringRule].filter(Boolean).join(' ');
  const next = sampleState.meta.exams[sampleState.meta.exams.findIndex(exam => exam.id === sample.exam.id) + 1];
  $('next-sample').textContent = next ? 'View next sample →' : 'Back to samples →';
  $('next-sample').title = next ? next.name : 'Return to all sample exams';
  $('processing-summary').textContent = processingText(sample);
  document.querySelectorAll('[data-stage]').forEach(button => {
    const active = button.dataset.stage === sample.stage;
    button.classList.toggle('active', active); button.setAttribute('aria-pressed', String(active));
  });
  resetConversion();
  if (!sameExam) {
    $('class-filter').replaceChildren(option('', 'All classes'));
    [...new Set(sample.rows.map(row => row.class_id))].sort().forEach(id => $('class-filter').append(option(id, `Class ${id}`)));
    $('combo-filter').replaceChildren(option('', 'All combinations'));
    // Choices come from the recognized sample, not the source's missing columns.
    ['FKB','FKG','FBG','HKB','HBG','HBP','HPG'].forEach(combo => $('combo-filter').append(option(combo, combo)));
    if (info.needs_review) $('combo-filter').append(option('__review__','Needs review'));
    $('track-filter').value = ''; $('student-search').value = '';
  }
  const canFilterChoices = info.selected && (sample.stage !== 'imported' || info.provided);
  $('combo-filter').disabled = !canFilterChoices; $('track-filter').disabled = !canFilterChoices;
  const columns = decorateColumns(sample.columns);
  if (!sampleState.table) {
    sampleState.table = new Tabulator('#exam-table', {
      height:'560px', layout:'fitColumns', data:sample.rows, columns,
      placeholder:'No matching students', initialSort:[{column:'student_number',dir:'asc'}],
      columnDefaults:{vertAlign:'middle',headerHozAlign:'left'},
      rowFormatter:row => {
        row.getElement().classList.toggle('exam-warning-row', Boolean(row.getData()._needs_review));
        row.getElement().classList.toggle('student-selected', row.getData().id === sampleState.selectedStudent);
      },
    });
    sampleState.table.on('tableBuilt', filterSampleTable);
    sampleState.table.on('rowClick', (event, row) => { if (!event.target.closest('button')) showConversion(row.getData()); });
  } else {
    sampleState.table.clearFilter();
    sampleState.table.setColumns(columns);
    sampleState.table.setData(sample.rows).then(() => {
      sampleState.table.setSort('student_number','asc');
      filterSampleTable(); sampleState.table.redraw(true);
    });
  }
}
async function showSample(examId, stage = 'calculated') {
  const revision = ++sampleState.revision;
  const sameExam = sampleState.current?.exam.id === Number(examId);
  const sample = await (await api(`/api/demo/samples/${examId}?stage=${stage}`)).json();
  if (revision !== sampleState.revision) return;
  sampleState.current = sample; sampleState.stage = stage;
  switchView('exam', false); history.replaceState(null, '', `#exam-${examId}`);
  renderSample(sample, sameExam);
}
async function routeHash() {
  const match = location.hash.match(/^#exam-(\d+)$/);
  if (match) await showSample(Number(match[1]));
  else switchView(location.hash.slice(1), false);
}
async function init() {
  [state.meta, sampleState.meta] = await Promise.all([
    api('/api/demo/catalog').then(response => response.json()),
    api('/api/demo/samples').then(response => response.json()),
  ]);
  for (const exam of state.meta.exams) $('report-exam').append(option(exam.id, exam.name));
  $('report-exam').value = state.meta.exams.at(-1).id;
  for (let index = 1; index <= 3; index++) {
    const select = $(`student-${index}`);
    if (index > 1) select.append(option('', 'None'));
    for (const student of state.meta.students) select.append(option(student.id, `${student.name} · ${student.combination}`));
    select.value = state.meta.students.find(student => student.name === state.meta.featured[index - 1].name).id;
  }
  state.meta.subjects.forEach(subject => $('trend-subject').append(option(subject.key, `${subject.code} · ${subject.name}`)));
  $('identity-example').innerHTML = sampleState.meta.identity_example.map(student => `<tr><td>${escapeHTML(student.name)}</td><td>${student.grade}</td><td>${student.number}</td><td>Class ${student.class_id}</td><td>${student.combination}</td></tr>`).join('');
  $('story-cards').innerHTML = state.meta.featured.map((story, index) => `<button type="button" class="story-card" data-story="${index}"><span class="eyebrow">${story.label}</span><strong>${story.name}</strong><p>${story.description}</p></button>`).join('');
  document.querySelectorAll('[data-story]').forEach(button => button.addEventListener('click', safely(async () => {
    const index = Number(button.dataset.story);
    $('student-1').value = state.meta.students.find(student => student.name === state.meta.featured[index].name).id;
    $('student-2').value = ''; $('student-3').value = '';
    $('chart-type').value = index === 2 ? 'radar' : 'line'; $('trend-subject').value = 'total'; $('trend-metric').value = 'score';
    await loadChart();
  })));
  document.querySelectorAll('[data-view]').forEach(button => button.addEventListener('click', () => switchView(button.dataset.view)));
  window.addEventListener('demo:view-change', event => { if (event.detail === 'exams') renderExamList(); });
  window.addEventListener('hashchange', safely(routeHash));
  $('explore-samples').addEventListener('click', () => switchView('exams'));
  $('back-exams').addEventListener('click', () => switchView('exams'));
  $('try-import').addEventListener('click', safely(() => showSample(4,'imported')));
  document.querySelectorAll('[data-stage]').forEach(button => button.addEventListener('click', safely(() => showSample(sampleState.current.exam.id, button.dataset.stage))));
  $('next-sample').addEventListener('click', safely(() => {
    const next = sampleState.meta.exams[sampleState.meta.exams.findIndex(exam => exam.id === sampleState.current.exam.id) + 1];
    return next ? showSample(next.id) : switchView('exams');
  }));
  ['class-filter','track-filter','combo-filter'].forEach(id => $(id).addEventListener('change', filterSampleTable));
  $('student-search').addEventListener('input', filterSampleTable);
  $('reset-filters').addEventListener('click', () => { ['class-filter','track-filter','combo-filter','student-search'].forEach(id => { $(id).value = ''; }); filterSampleTable(); });
  $('score-mode').addEventListener('change', safely(async () => { updateReportMode(); await loadChart(); }));
  ['student-1','student-2','student-3','chart-type','trend-subject','trend-metric'].forEach(id => $(id).addEventListener('change', safely(loadChart)));
  $('report-form').addEventListener('submit', downloadReport);
  updateReportMode();
  await loadChart();
  $('app-status').hidden = true; $('demo-content').hidden = false;
  await routeHash();
}
init().catch(error => { $('app-status').hidden = true; showError(error); });
