const button = document.querySelector('#toggle');
const flows = Array.from(document.querySelectorAll('details'));
function refresh() {
  button.textContent = flows.every(flow => flow.open) ? 'Collapse all flows' : 'Expand all flows';
}
button.hidden = false;
button.addEventListener('click', () => {
  const expand = flows.some(flow => !flow.open);
  flows.forEach(flow => { flow.open = expand; });
  refresh();
});
flows.forEach(flow => flow.addEventListener('toggle', refresh));
