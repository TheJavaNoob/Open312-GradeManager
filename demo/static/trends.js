'use strict';
(() => {
  const controls = {catalog:null, students:null, exams:null, selected:new Set(), metric:'total6', chart:null, ready:null, revision:0, updating:false};
  const palette = ['#2674b8','#c26735','#588542','#8e64b0','#b44972'];
  const chosen = name => document.querySelector(`input[name="${name}"]:checked`)?.value;
  const setRadio = (name, value) => { document.querySelector(`input[name="${name}"][value="${value}"]`).checked = true; };
  const selectedExams = () => controls.catalog.exams.filter(exam => controls.selected.has(exam.id));
  function status(message, error = false) {
    $('analysis-status').textContent = message;
    $('analysis-status').hidden = !message;
    $('analysis-status').classList.toggle('analysis-error', error);
  }
  function resetChart() {
    ++controls.revision;
    controls.chart?.destroy(); controls.chart = null;
    $('analysis-data').replaceChildren();
    $('analysis-chart-title').textContent = 'Exam comparison';
    $('analysis-chart-note').textContent = '';
  }
  function markCustom() {
    document.querySelectorAll('[data-preset]').forEach(button => button.setAttribute('aria-pressed','false'));
    $('analysis-preset-note').textContent = 'Custom comparison. Choose up to five students and any of the sample exams.';
  }
  function updateMetrics() {
    const exams = selectedExams();
    let available = new Set(exams.length ? [...exams[0].subject_keys,...exams[0].totals] : []);
    exams.slice(1).forEach(exam => { available = new Set([...available].filter(key => [...exam.subject_keys,...exam.totals].includes(key))); });
    if (exams.some(exam => exam.selected) && exams.some(exam => !exam.selected)) available.add('overall_rank');
    if (!available.has(controls.metric)) {
      controls.metric = ['overall_rank','total9','total6','total4','total3'].find(key => available.has(key)) || [...available][0];
    }
    $('analysis-metrics').replaceChildren();
    controls.catalog.metrics.filter(metric => available.has(metric.key)).forEach(metric => {
      const label = document.createElement('label');
      const input = document.createElement('input');
      input.type = 'radio'; input.name = 'analysis-metric'; input.value = metric.key; input.checked = metric.key === controls.metric;
      input.addEventListener('change', () => { controls.metric = input.value; markCustom(); refresh(); });
      label.append(input, document.createTextNode(metric.label));
      $('analysis-metrics').append(label);
    });
    updateModes();
  }
  function updateModes() {
    const radar = chosen('analysis-chart') === 'radar';
    $('analysis-metric-field').disabled = radar;
    const rankOnly = !radar && controls.metric === 'overall_rank';
    $('analysis-score-label').hidden = rankOnly;
    if (rankOnly && chosen('analysis-statistic') === 'score') setRadio('analysis-statistic','grade_rank');
    document.querySelectorAll('[name="analysis-statistic"]').forEach(input => {
      const labels = radar ? {score:'Score / maximum (%)',class_rank:'Class rank ratio',grade_rank:'Cohort rank ratio'} : {score:'Score',class_rank:'Class rank',grade_rank:'Cohort / track rank'};
      input.parentElement.lastChild.textContent = labels[input.value];
    });
    $('analysis-rule').textContent = radar
      ? 'Each spoke averages valid results from the selected exams. Scores use a 0–100 scale; K/B/P/G use converted scores in selected-subject exams. Rank ratios are higher-is-better (80% ≈ top 20%).'
      : `${controls.catalog.metrics.find(metric => metric.key === controls.metric)?.rule || 'Select exams to see their shared subjects and totals.'} ${chosen('analysis-statistic') === 'score' ? '' : 'Total cohort ranks use Physics/History tracks after subject selection; tooltips identify each comparison group.'}`;
  }
  function checkbox(cell) {
    const input = document.createElement('input');
    input.type = 'checkbox'; input.checked = controls.selected.has(cell.getRow().getData().id);
    input.setAttribute('aria-label', `Include ${cell.getRow().getData().name}`);
    return input;
  }
  function filterExams() {
    const query = $('analysis-search').value.trim().toLowerCase();
    const kind = $('analysis-kind').value, grade = $('analysis-grade').value;
    controls.exams.setFilter(exam =>
      (!query || exam.name.toLowerCase().includes(query)) && (!grade || exam.grade === Number(grade)) &&
      (!kind || (kind === 'selected' ? exam.selected : kind === 'nine' ? exam.totals.includes('total9') : !exam.selected && !exam.totals.includes('total9')))
    );
  }
  function filterStudents() {
    const classId = $('analysis-class').value;
    const current = [...controls.students.getValue()];
    // As in the original page, filtering never discards students already selected.
    controls.students.clearOptions();
    controls.students.addOptions(controls.catalog.students.filter(student => !classId || student.class_id === Number(classId) || current.includes(String(student.id))));
    controls.students.setValue(current, true);
    controls.students.refreshOptions(false);
  }
  async function preset(key) {
    const sample = controls.catalog.presets.find(item => item.key === key);
    controls.updating = true;
    ++controls.revision;
    $('analysis-class').value = ''; filterStudents();
    controls.students.setValue(sample.students.map(String), true);
    controls.selected = new Set(sample.exams);
    controls.metric = sample.metric;
    setRadio('analysis-chart',sample.chart); setRadio('analysis-statistic',sample.statistic);
    $('analysis-zero').checked = sample.chart === 'radar';
    ['analysis-search','analysis-kind','analysis-grade'].forEach(id => { $(id).value = ''; });
    filterExams();
    await controls.exams.replaceData(controls.catalog.exams.map(exam => ({...exam,choice:controls.selected.has(exam.id)})));
    updateMetrics(); controls.updating = false;
    $('analysis-preset-note').textContent = sample.description;
    document.querySelectorAll('[data-preset]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.preset === key)));
    await refresh();
  }
  function tooltip(context, payload) {
    const series = payload.series[context.datasetIndex];
    if (payload.chart === 'radar') {
      const value = series.values[context.dataIndex];
      return `${series.name}: ${fmt(value)}% · ${series.counts[context.dataIndex]} valid exam(s)`;
    }
    const point = series.points[context.dataIndex];
    return [`${series.name}: ${fmt(point.value)}`,`Class ${point.class_id} · ID ${point.student_number} · ${point.combination}`,`${point.scope}${point.population ? ` · ${point.population} valid results` : ''}`];
  }
  function renderTable(payload) {
    const radar = payload.chart === 'radar';
    $('analysis-data').innerHTML = `<table><caption class="sr-only">Comparison chart values</caption><thead><tr><th>Student</th>${payload.labels.map(label => `<th>${escapeHTML(label)}</th>`).join('')}</tr></thead><tbody>${payload.series.map(series => `<tr><th>${escapeHTML(series.name)}</th>${(radar ? series.values : series.points.map(point => point.value)).map((value,index) => `<td>${fmt(value)}${radar && value != null ? `% (n=${series.counts[index]})` : ''}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
  }
  function draw(payload) {
    controls.chart?.destroy();
    const radar = payload.chart === 'radar';
    const rank = payload.statistic !== 'score';
    const metric = controls.catalog.metrics.find(item => item.key === payload.metric);
    const values = payload.series.flatMap(series => radar ? series.values : series.points.map(point => point.value)).filter(value => value != null);
    const zero = $('analysis-zero').checked;
    const usedColors = new Set();
    const datasets = payload.series.map(series => {
      let colorIndex = (series.id - 1) % palette.length;
      while (usedColors.has(colorIndex)) colorIndex = (colorIndex + 1) % palette.length;
      usedColors.add(colorIndex);
      const color = palette[colorIndex];
      return {label:series.name,data:radar ? series.values : series.points.map(point => point.value),borderColor:color,backgroundColor:`${color}20`,pointBackgroundColor:color,borderWidth:2,pointRadius:4,pointHitRadius:8,fill:radar,spanGaps:false,tension:radar ? 0 : 0.1};
    });
    const title = radar ? `Subject profiles · ${rank ? 'rank ratios' : 'scores / maximum'}` : `${metric.label} · ${{score:'scores',class_rank:'class ranks',grade_rank:'cohort / track ranks'}[payload.statistic]}`;
    $('analysis-chart-title').textContent = title;
    $('analysis-chart').setAttribute('aria-label', title);
    controls.chart = new Chart($('analysis-chart'), {
      type:radar ? 'radar' : 'line', data:{labels:payload.labels,datasets},
      options:{responsive:true,maintainAspectRatio:false,animation:false,
        plugins:{legend:{position:'bottom'},tooltip:{callbacks:{label:context => tooltip(context,payload)}}},
        scales:radar ? {r:{min:zero ? 0 : Math.floor(Math.min(...values,100)*0.8),max:100,ticks:{callback:value => `${value}%`}}} : {y:{reverse:rank,beginAtZero:zero,min:rank ? (zero ? 0 : 1) : zero ? 0 : undefined,title:{display:true,text:rank ? 'Rank (lower is better)' : 'Score'}},x:{ticks:{maxRotation:35}}}
      },
    });
    $('analysis-chart-note').textContent = radar
      ? `Average of ${payload.exams.length} selected exam(s). Missing results are skipped separately for each spoke; hover to see the valid exam count. Different subject choices can leave gaps.`
      : `${payload.exams.length} exam(s), ordered by date. A gap means missing, unselected or unavailable data. ${rank ? 'Rank #1 is at the top.' : 'Recorded scores reflect each exam; paper difficulty can differ.'}`;
    renderTable(payload);
    if (!values.length) status('The selected students have no valid results for this comparison. Choose another metric or exam.');
  }
  async function refresh() {
    if (controls.updating) return;
    updateModes();
    const students = controls.students.getValue().map(Number);
    const exams = selectedExams().map(exam => exam.id);
    if (!students.length || !exams.length) {
      resetChart(); status('Choose at least one student and one exam.'); return;
    }
    const revision = ++controls.revision;
    status('Updating chart…');
    try {
      const response = await api('/api/demo/analysis/chart',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({students,exams,metric:controls.metric,statistic:chosen('analysis-statistic'),chart:chosen('analysis-chart')})});
      const payload = await response.json();
      if (revision !== controls.revision) return;
      status(''); draw(payload);
    } catch (error) {
      if (revision !== controls.revision) return;
      resetChart(); status(error.message,true);
    }
  }
  async function initialize() {
    controls.catalog = await (await api('/api/demo/analysis/catalog')).json();
    $('analysis-workspace').hidden = false;
    controls.students = new TomSelect('#analysis-students',{
      options:controls.catalog.students.map(student => ({...student,id:String(student.id)})),valueField:'id',labelField:'label',searchField:['name','student_number','history_numbers'],maxItems:5,maxOptions:120,plugins:['remove_button'],create:false,
      onChange:() => { if (!controls.updating) { markCustom(); refresh(); } },
    });
    [...new Set(controls.catalog.students.map(student => student.class_id))].sort().forEach(id => $('analysis-class').append(option(id,`Class ${id}`)));
    controls.exams = new Tabulator('#analysis-exams',{
      layout:'fitColumns', data:controls.catalog.exams.map(exam => ({...exam,choice:false})),initialSort:[{column:'date',dir:'asc'}],
      columns:[{title:'Exam',field:'name',minWidth:160,widthGrow:2,formatter:'textarea'},{title:'Date',field:'date',width:94},{title:'Use',field:'choice',width:48,headerSort:false,hozAlign:'center',formatter:checkbox,cellClick:(event,cell) => {
        const id = cell.getRow().getData().id;
        if (controls.selected.has(id)) controls.selected.delete(id); else controls.selected.add(id);
        cell.setValue(controls.selected.has(id)); markCustom(); updateMetrics(); refresh();
      }}],
    });
    await new Promise(resolve => controls.exams.on('tableBuilt',resolve));
    $('analysis-class').addEventListener('change',filterStudents);
    $('analysis-search').addEventListener('input',filterExams);
    ['analysis-kind','analysis-grade'].forEach(id => $(id).addEventListener('change',filterExams));
    $('analysis-select-all').addEventListener('click',() => {
      const rows = controls.exams.getData('active');
      const deselect = rows.every(exam => controls.selected.has(exam.id));
      controls.selected = new Set(deselect ? [] : rows.map(exam => exam.id));
      controls.exams.getRows().forEach(row => row.update({choice:controls.selected.has(row.getData().id)}));
      markCustom(); updateMetrics(); refresh();
    });
    document.querySelectorAll('[name="analysis-statistic"],[name="analysis-chart"]').forEach(input => input.addEventListener('change',() => { markCustom(); refresh(); }));
    $('analysis-zero').addEventListener('change',refresh);
    $('analysis-refresh').addEventListener('click',refresh);
    document.querySelectorAll('[data-preset]').forEach(button => button.addEventListener('click',() => preset(button.dataset.preset).catch(error => status(error.message,true))));
    await preset('totals');
  }
  function ensureInitialized() {
    if (!controls.ready) controls.ready = initialize().catch(error => { controls.ready = null; status(error.message,true); });
    else { controls.exams?.redraw(true); controls.chart?.resize(); }
  }
  window.addEventListener('demo:view-change',event => { if (event.detail === 'trends') ensureInitialized(); });
  if (!$('view-trends').hidden) ensureInitialized();
})();
