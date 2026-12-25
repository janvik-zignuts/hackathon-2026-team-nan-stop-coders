import { readXlsx } from './readXlsx';
import type { ImportFile, ImportRow } from './types';

const COLUMNS: Record<string, Exclude<keyof ImportRow, 'key'>> = {
  name: 'name',
  email: 'email',
  position: 'job',
  job: 'job',
  phone: 'phone',
  city: 'city',
  experience: 'experience',
  currentrole: 'role',
  currentcompany: 'company',
  canstartin: 'notice',
  notice: 'notice',
  skills: 'skills',
};

/** The API refuses the whole file for one longer cell. */
const MAX_CELL_LENGTH = 2000;

/** Quoted cells may hold commas, line breaks and doubled quotes. */
function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = '';
  let isQuoted = false;
  for (let index = 0; index < text.length; index += 1) {
    const char = text[index];
    if (isQuoted) {
      if (char !== '"') cell += char;
      else if (text[index + 1] === '"') {
        cell += '"';
        index += 1;
      } else isQuoted = false;
    } else if (char === '"') isQuoted = true;
    else if (char === ',') {
      row.push(cell);
      cell = '';
    } else if (char === '\n') {
      rows.push([...row, cell]);
      row = [];
      cell = '';
    } else if (char !== '\r') cell += char;
  }
  if (cell || row.length) rows.push([...row, cell]);
  return rows;
}

async function readCells(file: File): Promise<string[][]> {
  if (!/\.xlsx$/i.test(file.name)) return parseCsv(await file.text());
  try {
    return await readXlsx(file);
  } catch {
    throw new Error('This Excel file could not be read. Save it again as XLSX or CSV, without a password.');
  }
}

/** Reads the file in the browser, because the API takes rows of text. Headers may be in any order and case. */
export async function readImportFile(file: File): Promise<ImportFile> {
  const [header = [], ...lines] = await readCells(file);
  const columns = header.map((name) => COLUMNS[name.toLowerCase().replace(/[^a-z]/g, '')]);
  if (!(['name', 'email', 'job'] as const).every((column) => columns.includes(column))) {
    throw new Error('The first row needs the columns name, email and position. Try the sample file.');
  }

  const rows = lines
    .filter((cells) => cells.some((cell) => cell.trim()))
    .map((cells, key) => {
      const row: ImportRow = {
        key,
        name: '',
        email: '',
        job: '',
        phone: '',
        city: '',
        experience: '',
        role: '',
        company: '',
        notice: '',
        skills: '',
      };
      columns.forEach((column, index) => {
        if (column) row[column] = cells[index]?.trim().slice(0, MAX_CELL_LENGTH) ?? '';
      });
      return row;
    });
  if (!rows.length) throw new Error('This file has no candidates. Add one row for each candidate.');
  return { fileName: file.name, rows };
}
