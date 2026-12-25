/** Saves text as a file on the reader's computer. The mark at the start tells Excel that the text is UTF-8. */
export function downloadCsv(filename: string, content: string) {
  const url = URL.createObjectURL(new Blob(['\uFEFF', content.replace(/^\uFEFF/, '')], { type: 'text/csv' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  // Some browsers start reading the file only after the click is handled.
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
