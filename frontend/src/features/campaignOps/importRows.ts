import type { ImportRow } from './types';

/** The server's limit for one upload. */
export const MAX_IMPORT_ROWS = 1000;

/** The names people give each column, without spaces and signs. The first one is used in the example file. */
const COLUMNS: Record<keyof ImportRow, readonly string[]> = {
  name: ['name', 'fullname', 'candidatename', 'candidate', 'studentname'],
  email: ['email', 'emailaddress', 'emailid', 'mail', 'mailid'],
  phone: ['phone', 'phonenumber', 'mobile', 'mobilenumber', 'contact', 'contactnumber'],
  degree: ['degree', 'qualification', 'course', 'education'],
  year: ['year', 'graduationyear', 'passingyear', 'yearofpassing', 'passoutyear', 'batch'],
  marks: ['marks', 'marksinpercent', 'percentage', 'percent', 'markspercent'],
  experience: ['experience', 'experienceinyears', 'yearsofexperience', 'experienceyears'],
  location: ['location', 'city', 'place'],
  source: ['source', 'candidatesource', 'camefrom'],
};
const FIELDS = Object.keys(COLUMNS) as (keyof ImportRow)[];

const simple = (text: string) => text.toLowerCase().replace(/[^a-z]/g, '');

/** Splits text from a CSV file or a pasted table. Quoted values can hold separators, quotes and new lines. */
function parseTable(text: string): string[][] {
  const content = text.replace(/^\uFEFF/, '');
  const firstLine = content.slice(0, content.search(/[\r\n]|$/));
  // A copied spreadsheet has tabs. Some countries save CSV with semicolons.
  const separator = ['\t', ';', ','].reduce((best, sign) =>
    firstLine.split(sign).length > firstLine.split(best).length ? sign : best,
  );

  const table: string[][] = [];
  let line: string[] = [];
  let value = '';
  let isQuoted = false;
  const endValue = () => {
    line.push(value.trim());
    value = '';
  };
  const endLine = () => {
    endValue();
    if (line.some(Boolean)) table.push(line);
    line = [];
  };

  for (let index = 0; index < content.length; index += 1) {
    const sign = content[index];
    if (isQuoted) {
      if (sign !== '"') value += sign;
      else if (content[index + 1] === '"') {
        value += '"';
        index += 1;
      } else isQuoted = false;
    } else if (sign === '"' && !value.trim()) {
      isQuoted = true;
      value = '';
    } else if (sign === separator) endValue();
    else if (sign === '\n' || sign === '\r') endLine();
    else value += sign;
  }
  endLine();
  return table;
}

export type ParsedRows = { rows: ImportRow[]; problem: null } | { rows: null; problem: string };

/** Reads people from text. The server checks the values, so here only the columns are matched. */
export function readImportRows(text: string): ParsedRows {
  const [header, ...lines] = parseTable(text);
  if (!header) return { rows: null, problem: 'There is nothing to read. Add at least one person.' };

  const names = header.map(simple);
  const places = FIELDS.map((field) => ({ field, at: names.findIndex((name) => COLUMNS[field].includes(name)) }));
  const isFound = (field: keyof ImportRow) => places.some((place) => place.field === field && place.at >= 0);
  if (!isFound('email') || !isFound('name')) {
    return { rows: null, problem: 'The first line must name the columns, with at least "name" and "email".' };
  }
  if (!lines.length) return { rows: null, problem: 'There are column names, but no people below them.' };
  if (lines.length > MAX_IMPORT_ROWS) {
    return {
      rows: null,
      problem: `This list has ${lines.length.toLocaleString('en')} people. Add up to 1,000 at a time.`,
    };
  }
  return {
    problem: null,
    rows: lines.map((line) =>
      Object.fromEntries(places.filter(({ at }) => line[at]).map(({ field, at }) => [field, line[at]])),
    ),
  };
}

export const EXAMPLE_CSV = [
  FIELDS.map((field) => COLUMNS[field][0]).join(','),
  'Meera Joshi,meera@mail.example,+91 98765 43210,BTech,2026,78.5,0,Pune,Referral',
].join('\n');
