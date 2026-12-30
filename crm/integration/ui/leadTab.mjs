export function leadTab(hash, tabs) {
  const requested = (hash || '').replace(/^#/, '').split('/')[0]
  return tabs.some(t => t.value === requested) ? requested : 'data'
}
