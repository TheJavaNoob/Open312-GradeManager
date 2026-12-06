'use strict';
const $ = id => document.getElementById(id);
const escapeHTML = value => String(value).replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
const fmt = value => value == null ? '—' : Number(value).toLocaleString('en-US', {maximumFractionDigits: 1});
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
function option(value, text) { const node = document.createElement('option'); node.value = value; node.textContent = text; return node; }
function switchView(view, updateHash = true) {
  if (!['overview','exams','exam','trends'].includes(view)) view = 'overview';
  document.querySelectorAll('.view').forEach(node => { node.hidden = node.id !== `view-${view}`; });
  document.querySelectorAll('[data-view]').forEach(node => {
    const active = node.dataset.view === (view === 'exam' ? 'exams' : view);
    node.classList.toggle('active', active);
    if (active) node.setAttribute('aria-current', 'page'); else node.removeAttribute('aria-current');
  });
  if (updateHash) history.replaceState(null, '', `#${view}`);
  window.dispatchEvent(new CustomEvent('demo:view-change', {detail:view}));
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
  sampleState.meta = await (await api('/api/demo/samples')).json();
  $('identity-example').innerHTML = sampleState.meta.identity_example.map(student => `<tr><td>${escapeHTML(student.name)}</td><td>${student.grade}</td><td>${student.number}</td><td>Class ${student.class_id}</td><td>${student.combination}</td></tr>`).join('');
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
  $('app-status').hidden = true; $('demo-content').hidden = false;
  await routeHash();
}
init().catch(error => { $('app-status').hidden = true; showError(error); });
