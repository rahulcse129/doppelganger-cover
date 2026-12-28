(() => {
  'use strict';
  const data = window.PATRAM_PAGE_DATA;
  if (!data) return;
  const $ = id => document.getElementById(id);
  const labels = {invoice_number:'Invoice number', invoice_date:'Invoice date', supplier:'Supplier', quantity:'Quantity', unit_rate:'Unit rate', subtotal:'Subtotal', tax_rate:'Tax rate', tax_amount:'Tax amount', total:'Total'};
  const descriptions = {
    value_swap: ['Swap the invoice number', 'Replace the localized number with a new value. Expect the replacement to be read, while supported unrelated fields stay unchanged.'],
    evidence_drop: ['Remove direct and derivable evidence', 'Erase the six connected numeric fields and the repeated total. Expect explicit nulls, including where arithmetic could otherwise reconstruct the answer.'],
    distractor_shift: ['Change an independent field', 'Change the supplier while preserving the numeric evidence. Expect the total to remain the same and the supplier to match the replacement.']
  };
  let selected;
  function valueNode(value) {
    const node = document.createElement(value === null ? 'code' : 'span');
    node.textContent = value === null ? 'null' : String(value);
    return node;
  }
  function select(operator, focus = false) {
    const sample = data.samples.find(s => s.operator === operator);
    if (!sample) return;
    selected = sample;
    for (const tab of document.querySelectorAll('[data-operator]')) {
      const active = tab.dataset.operator === operator;
      tab.setAttribute('aria-selected', String(active)); tab.tabIndex = active ? 0 : -1;
      if (active && focus) tab.focus();
    }
    $('sample-panel').setAttribute('aria-labelledby', 'tab-' + operator);
    $('sample-title').textContent = descriptions[operator][0];
    $('sample-description').textContent = descriptions[operator][1];
    $('original-image').src = sample.originalImage; $('original-link').href = sample.originalImage;
    $('test-image').src = sample.testImage; $('test-link').href = sample.testImage;
    $('relation-count').textContent = `${sample.relations.filter(r => r.outcome === 'pass').length}/${sample.relations.length}`;
    $('sample-latency').textContent = `${sample.seconds.toFixed(2)}s · Actual T4 reader call`;
    const body = $('relations-body'); body.replaceChildren();
    for (const relation of sample.relations) {
      const row = document.createElement('tr');
      const field = document.createElement('td'); field.textContent = labels[relation.field_id] || relation.field_id; row.append(field);
      for (const value of [relation.expected_value, relation.observed_value]) { const cell = document.createElement('td'); cell.append(valueNode(value)); row.append(cell); }
      const outcome = document.createElement('td'); const status = document.createElement('span');
      status.className = relation.outcome === 'pass' ? 'pass' : ''; status.textContent = relation.outcome === 'pass' ? 'Passed' : relation.outcome;
      outcome.append(status); row.append(outcome); body.append(row);
    }
    try { $('raw-output').textContent = JSON.stringify(JSON.parse(sample.rawOutput), null, 2); }
    catch { $('raw-output').textContent = sample.rawOutput; }
    $('record-id').textContent = sample.recordId; $('test-id').textContent = sample.testId; $('source-sha').textContent = sample.sourceSha256;
  }
  const tabs = [...document.querySelectorAll('[data-operator]')];
  for (const tab of tabs) {
    tab.addEventListener('click', () => select(tab.dataset.operator));
    tab.addEventListener('keydown', event => {
      let index = tabs.indexOf(tab);
      if (event.key === 'ArrowRight') index = (index + 1) % tabs.length;
      else if (event.key === 'ArrowLeft') index = (index + tabs.length - 1) % tabs.length;
      else if (event.key === 'Home') index = 0;
      else if (event.key === 'End') index = tabs.length - 1;
      else return;
      event.preventDefault(); select(tabs[index].dataset.operator, true);
    });
  }
  $('download-sample').addEventListener('click', () => {
    const blob = new Blob([JSON.stringify(selected, null, 2)], {type:'application/json'});
    const url = URL.createObjectURL(blob); const link = document.createElement('a');
    link.href = url; link.download = selected.operator + '-verified-replay.json'; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  $('coverage').replaceChildren(document.createTextNode((data.calibration.coverage * 100).toFixed(2)), Object.assign(document.createElement('span'), {textContent:'%'}));
  if (data.heldout) {
    const result = data.heldout;
    $('heldout-title').textContent = 'Held-out evaluation. Verified results.';
    $('heldout-description').textContent = `${result.documents} synthetic held-out invoices: ${(result.coverage * 100).toFixed(2)}% accepted coverage, ${result.incorrectAccepted}/${result.accepted} observed incorrect accepted fields. Metadata-assisted scope; not a guarantee of runtime reliability.`;
    $('heldout-status').textContent = 'VERIFIED HELD-OUT METRICS AVAILABLE';
    const link = document.createElement('a'); link.className = 'text-link'; link.href = 'evidence/heldout-metrics.json'; link.textContent = 'Inspect final metrics ↗';
    $('heldout-description').after(link);
    document.querySelector('.scope-band strong').textContent = 'Verified held-out metrics are now available below.';
  }
  const requested = new URLSearchParams(location.search).get('operator');
  select(data.samples.some(sample => sample.operator === requested) ? requested : 'value_swap');
})();
