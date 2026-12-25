const toCell = (text: string) => (/[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text);

export const toCsv = (rows: readonly (readonly string[])[]) =>
  rows.map((cells) => cells.map(toCell).join(',')).join('\r\n');

/** Saves CSV text as a file in the browser. */
export function saveCsv(filename: string, text: string) {
  // The first character tells Excel that the text is UTF-8.
  const url = URL.createObjectURL(new Blob([`\uFEFF${text}`], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
