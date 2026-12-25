import { readTable } from '@/lib/importFile/readTable';
import { saveCsv, toCsv } from '@/lib/importFile/saveCsv';

import type { UploadRow } from './types';

const COLUMNS: Record<string, keyof UploadRow> = {
  name: 'name',
  fullname: 'name',
  email: 'email',
  phone: 'phone',
  degree: 'degree',
  year: 'year',
  graduationyear: 'year',
  marks: 'marks',
  markspercent: 'marks',
  experience: 'experience',
  experienceyears: 'experience',
  location: 'location',
  city: 'location',
  source: 'source',
};

export const EMPTY_ROW: UploadRow = {
  name: '',
  email: '',
  phone: '',
  degree: '',
  year: '',
  marks: '',
  experience: '',
  location: '',
  source: '',
};

/** The API takes no more in one list. */
export const MAX_PEOPLE = 1000;
/** The API refuses the whole list for one longer cell. */
const MAX_CELL_LENGTH = 2000;

export type PeopleFile = { fileName: string; rows: UploadRow[] };

/** Reads the file in the browser, because the API takes rows of text. Columns may be in any order and case. */
export async function readPeopleFile(file: File): Promise<PeopleFile> {
  const [header = [], ...lines] = await readTable(file);
  const columns = header.map((name) => COLUMNS[name.toLowerCase().replace(/[^a-z]/g, '')]);
  if (!columns.includes('name') || !columns.includes('email')) {
    throw new Error('The first row needs the columns name and email. Try the sample file.');
  }

  const rows = lines
    .filter((cells) => cells.some((cell) => cell.trim()))
    .map((cells) => {
      const row = { ...EMPTY_ROW };
      columns.forEach((column, index) => {
        if (column) row[column] = cells[index]?.trim().slice(0, MAX_CELL_LENGTH) ?? '';
      });
      return row;
    });
  if (!rows.length) throw new Error('This file has nobody in it. Add one row for each person.');
  if (rows.length > MAX_PEOPLE) {
    throw new Error(`This file has ${rows.length} people. Split it into files of up to ${MAX_PEOPLE}.`);
  }
  return { fileName: file.name, rows };
}

/** Made-up people. example.com belongs to nobody, so no real person can get an email. */
export const downloadSample = () =>
  saveCsv(
    'campaign-people-sample.csv',
    toCsv([
      ['Name', 'Email', 'Phone', 'Degree', 'Graduation year', 'Marks', 'Experience', 'Location', 'Source'],
      [
        'Asha Verma',
        'asha.verma@example.com',
        '+91 90000 00001',
        'B.Tech',
        '2026',
        '78.5',
        '0',
        'Ahmedabad',
        'Referral',
      ],
      ['Rohan Das', 'rohan.das@example.com', '+91 90000 00002', 'MCA', '2025', '71', '1.5', 'Pune', 'LinkedIn'],
      ['Meena Iyer', 'meena.iyer@example.com', '', 'B.Sc', '2026', '', '', 'Chennai', ''],
    ]),
  );
