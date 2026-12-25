import { buildPdf, type PageText } from './buildPdf';

type Line = { label: string; value: string };

/** What an invoice and a receipt have in common. Every value is ready to show. */
export type SheetDocument = {
  title: string;
  subtitle: string;
  date: string;
  parties: { heading: string; name: string; lines: string[] }[];
  /** Up to three, side by side. */
  details: Line[];
  item: { name: string; note: string; credits?: string; amount: string };
  /** The lines above the total. */
  sums: Line[];
  total: Line;
  footer: string;
};

// A4 in CSS pixels, drawn at three times that size so that it prints sharply.
const WIDTH = 794;
const HEIGHT = 1123;
const SCALE = 3;
const MARGIN = 53;
const INNER = WIDTH - 2 * MARGIN;
const GAP = 24;

/** The same bars as `components/logo.tsx`, on its 44 by 40 grid. */
const LOGO_BARS = [
  { x: 1, y: 2 },
  { x: 10, y: 9 },
  { x: 19, y: 16 },
  { x: 28, y: 9 },
  { x: 37, y: 2 },
];

type Color =
  'background' | 'foreground' | 'muted' | 'muted-foreground' | 'primary' | 'secondary' | 'border' | 'logo-accent';

type TextStyle = { size: number; weight?: 400 | 700 | 800; color?: Color; align?: 'left' | 'right' };
type Box = { x: number; y: number; width: number };

const LABEL: TextStyle = { size: 11, weight: 700, color: 'muted-foreground' };
const lineHeight = (size: number) => Math.round(size * 1.45);

function createPen(context: CanvasRenderingContext2D) {
  // The colours and the font come from the design tokens, so the file looks like the screen.
  const tokens = getComputedStyle(document.documentElement);
  const fontFamily = getComputedStyle(document.body).fontFamily;
  const texts: PageText[] = [];

  const setFill = (color: Color) => {
    context.fillStyle = tokens.getPropertyValue(`--${color}`).trim();
  };
  const setFont = ({ size, weight = 400 }: TextStyle) => {
    context.font = `${weight} ${size}px ${fontFamily}`;
  };

  /** Breaks at spaces, and inside a word only when the word alone is too long. */
  const wrap = (text: string, width: number) => {
    const fits = (value: string) => context.measureText(value).width <= width;
    const lines: string[] = [];
    for (const paragraph of text.split(/\r?\n/)) {
      let line = '';
      for (const word of paragraph.split(/\s+/)) {
        const next = line ? `${line} ${word}` : word;
        if (fits(next)) {
          line = next;
          continue;
        }
        if (line) lines.push(line);
        line = '';
        for (const character of word) {
          if (line && !fits(line + character)) {
            lines.push(line);
            line = '';
          }
          line += character;
        }
      }
      lines.push(line);
    }
    return lines;
  };

  return {
    texts,
    rect: (color: Color, { x, y, width }: Box, height: number, radius = 0) => {
      setFill(color);
      context.beginPath();
      context.roundRect(x, y, width, height, radius);
      context.fill();
    },
    /** The height that `write` would use. */
    measure: (text: string, width: number, style: TextStyle) => {
      setFont(style);
      return wrap(text, width).length * lineHeight(style.size);
    },
    /** Writes from the top of the box and returns where the text ends. */
    write: (text: string, { x, y, width }: Box, style: TextStyle) => {
      const { size, color = 'foreground', align = 'left' } = style;
      setFont(style);
      setFill(color);
      let top = y;
      for (const line of wrap(text, width)) {
        const left = align === 'right' ? x + width - context.measureText(line).width : x;
        const baseline = top + (lineHeight(size) - size) / 2 + size * 0.8;
        context.fillText(line, left, baseline);
        if (line) texts.push({ text: line, x: left, y: baseline, size });
        top += lineHeight(size);
      }
      return top;
    },
  };
}

type Pen = ReturnType<typeof createPen>;

function drawHeader(pen: Pen, { title, subtitle, date }: SheetDocument) {
  pen.rect('primary', { x: 0, y: 0, width: WIDTH }, 8);

  const top = 56;
  const unit = 0.7;
  LOGO_BARS.forEach(({ x, y }, index) =>
    pen.rect(
      index === 2 ? 'logo-accent' : 'primary',
      { x: MARGIN + x * unit, y: top + y * unit, width: 6 * unit },
      22 * unit,
      3 * unit,
    ),
  );
  const nameEnd = pen.write('Verviq AI', { x: MARGIN + 40, y: top - 2, width: 200 }, { size: 21, weight: 800 });

  const box = { x: WIDTH - MARGIN - 420, width: 420 };
  let y = pen.write(title, { ...box, y: top - 8 }, { size: 30, weight: 800, align: 'right' });
  y = pen.write(subtitle, { ...box, y }, { size: 16, weight: 700, align: 'right' });
  y = pen.write(date, { ...box, y }, { size: 13, color: 'muted-foreground', align: 'right' });
  return Math.max(y, nameEnd) + 32;
}

function drawParties(pen: Pen, { parties }: SheetDocument, top: number) {
  const width = (INNER - GAP) / 2;
  const ends = parties.map(({ heading, name, lines }, index) => {
    const box = { x: MARGIN + index * (width + GAP), width };
    let y = pen.write(heading.toUpperCase(), { ...box, y: top }, LABEL) + 4;
    y = pen.write(name, { ...box, y }, { size: 16, weight: 800 }) + 2;
    for (const line of lines) y = pen.write(line, { ...box, y }, { size: 13, color: 'muted-foreground' });
    return y;
  });
  return Math.max(top, ...ends) + 28;
}

function drawDetails(pen: Pen, { details }: SheetDocument, top: number) {
  const padding = 16;
  const width = (INNER - 2 * padding - 2 * GAP) / 3;
  const style: TextStyle = { size: 14, weight: 700 };
  const height = Math.max(...details.map(({ value }) => pen.measure(value, width, style)));
  const labelHeight = lineHeight(11) + 2;

  pen.rect('muted', { x: MARGIN, y: top, width: INNER }, height + labelHeight + 2 * padding, 12);
  details.forEach(({ label, value }, index) => {
    const box = { x: MARGIN + padding + index * (width + GAP), width };
    pen.write(label.toUpperCase(), { ...box, y: top + padding }, LABEL);
    pen.write(value, { ...box, y: top + padding + labelHeight }, style);
  });
  return top + height + labelHeight + 2 * padding + 32;
}

function drawItem(pen: Pen, { item }: SheetDocument, top: number) {
  const right = WIDTH - MARGIN;
  const name = { x: MARGIN, width: INNER - 280 };
  const credits = { x: right - 260, width: 100 };
  const amount = { x: right - 150, width: 150 };

  pen.write('DESCRIPTION', { ...name, y: top }, LABEL);
  if (item.credits) pen.write('CREDITS', { ...credits, y: top }, { ...LABEL, align: 'right' });
  let y = pen.write('AMOUNT', { ...amount, y: top }, { ...LABEL, align: 'right' }) + 8;
  pen.rect('foreground', { x: MARGIN, y, width: INNER }, 2);

  y += 14;
  if (item.credits) pen.write(item.credits, { ...credits, y }, { size: 14, align: 'right' });
  pen.write(item.amount, { ...amount, y }, { size: 14, weight: 700, align: 'right' });
  y = pen.write(item.name, { ...name, y }, { size: 14, weight: 800 });
  y = pen.write(item.note, { ...name, y }, { size: 13, color: 'muted-foreground' }) + 12;
  pen.rect('border', { x: MARGIN, y, width: INNER }, 1);
  return y + 24;
}

function drawTotals(pen: Pen, { sums, total }: SheetDocument, top: number) {
  const width = 330;
  const x = WIDTH - MARGIN - width;
  let y = top;
  for (const { label, value } of sums) {
    pen.write(label, { x, y, width: width / 2 }, { size: 14, color: 'muted-foreground' });
    y = pen.write(value, { x: x + width / 2, y, width: width / 2 }, { size: 14, weight: 700, align: 'right' }) + 8;
  }
  pen.rect('secondary', { x, y: y + 4, width }, 50, 12);
  const inner = width - 32;
  pen.write(total.label, { x: x + 16, y: y + 16, width: inner / 2 }, { size: 17, weight: 800 });
  pen.write(
    total.value,
    { x: x + 16 + inner / 2, y: y + 16, width: inner / 2 },
    { size: 17, weight: 800, align: 'right' },
  );
  return y + 54 + 40;
}

const toJpeg = (canvas: HTMLCanvasElement) =>
  new Promise<Blob>((resolve, reject) =>
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error('The PDF could not be made.'))),
      'image/jpeg',
      0.92,
    ),
  );

/** Draws the document on one A4 page. In the browser only. */
export async function createSheetPdf(sheet: SheetDocument, fileTitle: string): Promise<Blob> {
  const canvas = document.createElement('canvas');
  canvas.width = WIDTH * SCALE;
  canvas.height = HEIGHT * SCALE;
  const context = canvas.getContext('2d', { alpha: false });
  if (!context) throw new Error('The PDF could not be made in this browser.');
  context.scale(SCALE, SCALE);

  // A weight that no text on the screen uses yet is not loaded, and would be drawn in another font.
  const fontFamily = getComputedStyle(document.body).fontFamily;
  await Promise.all([400, 700, 800].map((weight) => document.fonts.load(`${weight} 16px ${fontFamily}`, 'Aa₹')));

  const pen = createPen(context);
  pen.rect('background', { x: 0, y: 0, width: WIDTH }, HEIGHT);
  let y = drawHeader(pen, sheet);
  y = drawParties(pen, sheet, y);
  y = drawDetails(pen, sheet, y);
  y = drawItem(pen, sheet, y);
  y = drawTotals(pen, sheet, y);
  pen.rect('border', { x: MARGIN, y, width: INNER }, 1);
  pen.write(sheet.footer, { x: MARGIN, y: y + 12, width: INNER }, { size: 11, color: 'muted-foreground' });

  return buildPdf({
    image: await toJpeg(canvas),
    imageWidth: canvas.width,
    imageHeight: canvas.height,
    width: WIDTH,
    height: HEIGHT,
    texts: pen.texts,
    title: fileTitle,
  });
}
