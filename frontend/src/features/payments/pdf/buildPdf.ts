/** A line of text on the page, in CSS pixels from the top left. `y` is the line that the letters stand on. */
export type PageText = { text: string; x: number; y: number; size: number };

type Page = {
  /** The whole page as a JPEG. */
  image: Blob;
  imageWidth: number;
  imageHeight: number;
  /** Page size in CSS pixels. */
  width: number;
  height: number;
  /** The same words as in the image, laid invisibly over it, so they can be searched and copied. */
  texts: readonly PageText[];
  title: string;
};

/** A PDF counts in points: 72 to an inch, where CSS has 96 pixels. */
const POINTS = 0.75;

const toBytes = (text: string) => Uint8Array.from(text, (character) => character.charCodeAt(0));
const toPoints = (pixels: number) => (pixels * POINTS).toFixed(2);

/** The built-in PDF fonts know Latin letters only. The image shows the real character. */
const toLatin = (text: string) =>
  text
    .replaceAll('₹', 'Rs ')
    .replace(/[^\x20-\x7e\xa0-\xff]/g, '?')
    .replace(/[\\()]/g, '\\$&');

/** UTF-16 in hexadecimal, which allows every script in the title. */
const toHexText = (text: string) =>
  `<FEFF${Array.from({ length: text.length }, (_, index) => text.charCodeAt(index).toString(16).padStart(4, '0')).join('')}>`;

/** One page with an image and its text. Written by hand, because the app has no PDF library. */
export async function buildPdf({ image, imageWidth, imageHeight, width, height, texts, title }: Page): Promise<Blob> {
  const jpeg = new Uint8Array(await image.arrayBuffer());
  const content = toBytes(
    [
      `q ${toPoints(width)} 0 0 ${toPoints(height)} 0 0 cm /Im1 Do Q`,
      'BT 3 Tr',
      ...texts.map(
        ({ text, x, y, size }) =>
          `/F1 ${toPoints(size)} Tf 1 0 0 1 ${toPoints(x)} ${toPoints(height - y)} Tm (${toLatin(text)}) Tj`,
      ),
      'ET',
    ].join('\n'),
  );

  const parts: Uint8Array<ArrayBuffer>[] = [];
  const offsets: number[] = [];
  let length = 0;
  const add = (part: string | Uint8Array<ArrayBuffer>) => {
    const bytes = typeof part === 'string' ? toBytes(part) : part;
    parts.push(bytes);
    length += bytes.length;
  };
  // Objects are numbered from 1, in the order they are added.
  const addObject = (dictionary: string, stream?: Uint8Array<ArrayBuffer>) => {
    offsets.push(length);
    add(`${offsets.length} 0 obj\n${dictionary}\n`);
    if (stream) {
      add('stream\n');
      add(stream);
      add('\nendstream\n');
    }
    add('endobj\n');
  };

  // The second line tells other programs that the file is not plain text.
  add('%PDF-1.4\n%\xe2\xe3\xcf\xd3\n');
  addObject('<< /Type /Catalog /Pages 2 0 R >>');
  addObject('<< /Type /Pages /Kids [3 0 R] /Count 1 >>');
  addObject(
    `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${toPoints(width)} ${toPoints(height)}] /Contents 4 0 R ` +
      '/Resources << /XObject << /Im1 5 0 R >> /Font << /F1 6 0 R >> >> >>',
  );
  addObject(`<< /Length ${content.length} >>`, content);
  addObject(
    `<< /Type /XObject /Subtype /Image /Width ${imageWidth} /Height ${imageHeight} /ColorSpace /DeviceRGB ` +
      `/BitsPerComponent 8 /Filter /DCTDecode /Length ${jpeg.length} >>`,
    jpeg,
  );
  addObject('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>');
  addObject(`<< /Title ${toHexText(title)} >>`);

  const tableStart = length;
  add(`xref\n0 ${offsets.length + 1}\n0000000000 65535 f \n`);
  for (const offset of offsets) add(`${String(offset).padStart(10, '0')} 00000 n \n`);
  add(
    `trailer\n<< /Size ${offsets.length + 1} /Root 1 0 R /Info ${offsets.length} 0 R >>\nstartxref\n${tableStart}\n%%EOF\n`,
  );

  return new Blob(parts, { type: 'application/pdf' });
}
