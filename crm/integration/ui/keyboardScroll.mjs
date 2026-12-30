export function shouldFocusLeadContent(event, doctype) {
  return doctype === 'CRM Lead' && !event.defaultPrevented && event.button === 0 &&
    !event.ctrlKey && !event.metaKey && !event.altKey && !event.shiftKey &&
    !event.target?.closest('input,textarea,select,button,a,summary,[contenteditable],[role="tab"],[role="dialog"],[role="combobox"],[role="textbox"]')
}
