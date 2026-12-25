const END_OF_ZIP = 0x06054b50;
const ZIP_ENTRY = 0x02014b50;
const END_SIZE = 22;
const DEFLATED = 8;

/** The files inside a zip, unpacked only when they are asked for. */
function openZip(buffer: ArrayBuffer) {
  const view = new DataView(buffer);
  let end = buffer.byteLength - END_SIZE;
  while (end >= 0 && view.getUint32(end, true) !== END_OF_ZIP) end -= 1;
  if (end < 0) throw new Error('Not a zip file');

  const entries = new Map<string, { start: number; size: number; method: number }>();
  let at = view.getUint32(end + 16, true);
  for (let left = view.getUint16(end + 10, true); left > 0 && view.getUint32(at, true) === ZIP_ENTRY; left -= 1) {
    const nameLength = view.getUint16(at + 28, true);
    const name = new TextDecoder().decode(new Uint8Array(buffer, at + 46, nameLength));
    entries.set(name, {
      method: view.getUint16(at + 10, true),
      size: view.getUint32(at + 20, true),
      start: view.getUint32(at + 42, true),
    });
    at += 46 + nameLength + view.getUint16(at + 30, true) + view.getUint16(at + 32, true);
  }

  return async (name: string): Promise<Document | null> => {
    const entry = entries.get(name);
    if (!entry) return null;
    const { start, size, method } = entry;
    const dataStart = start + 30 + view.getUint16(start + 26, true) + view.getUint16(start + 28, true);
    const packed = new Blob([new Uint8Array(buffer, dataStart, size)]);
    const text =
      method === DEFLATED
        ? await new Response(packed.stream().pipeThrough(new DecompressionStream('deflate-raw'))).text()
        : await packed.text();
    return new DOMParser().parseFromString(text, 'application/xml');
  };
}

const findAll = (parent: Document | Element, name: string) => [...parent.getElementsByTagNameNS('*', name)];

/** The text of a cell, which may be split into parts with their own style. Skips Japanese reading aids. */
const joinText = (element: Element) =>
  findAll(element, 't')
    .filter((part) => part.parentElement?.localName !== 'rPh')
    .map((part) => part.textContent ?? '')
    .join('');

/** "C12" is column 2. */
function toColumnIndex(reference: string): number {
  let index = 0;
  for (const letter of reference.replace(/[^A-Z]/g, '')) index = index * 26 + letter.charCodeAt(0) - 64;
  return index - 1;
}

/** The first sheet of an Excel file as text, row by row. */
export async function readXlsx(file: File): Promise<string[][]> {
  const readXml = openZip(await file.arrayBuffer());
  const [workbook, links, strings] = await Promise.all([
    readXml('xl/workbook.xml'),
    readXml('xl/_rels/workbook.xml.rels'),
    readXml('xl/sharedStrings.xml'),
  ]);
  const firstSheet = workbook && findAll(workbook, 'sheet')[0];
  const linkId = firstSheet && [...firstSheet.attributes].find(({ name }) => name.endsWith(':id'))?.value;
  const target = links && findAll(links, 'Relationship').find((link) => link.getAttribute('Id') === linkId);
  const path = target?.getAttribute('Target') ?? 'worksheets/sheet1.xml';
  const sheet = await readXml(path.startsWith('/') ? path.slice(1) : `xl/${path}`);
  if (!sheet) throw new Error('No sheet in the file');

  const sharedTexts = strings ? findAll(strings, 'si').map(joinText) : [];
  const readCell = (cell: Element): string => {
    const type = cell.getAttribute('t');
    if (type === 'inlineStr') return joinText(cell);
    const value = findAll(cell, 'v')[0]?.textContent ?? '';
    if (type === 's') return sharedTexts[Number(value)] ?? '';
    // Excel may store a long number, such as a phone, as 9.19E+11.
    return !type || type === 'n' ? value && String(Number(value)) : value;
  };

  return findAll(sheet, 'row').map((row) => {
    const cells: string[] = [];
    for (const cell of findAll(row, 'c')) {
      const reference = cell.getAttribute('r');
      cells[reference ? toColumnIndex(reference) : cells.length] = readCell(cell);
    }
    return Array.from(cells, (text) => text ?? '');
  });
}
