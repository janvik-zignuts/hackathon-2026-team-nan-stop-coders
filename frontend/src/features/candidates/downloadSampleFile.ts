import { EXPERIENCE_BAND_LABELS, NOTICE_PERIOD_LABELS } from './display';
import type { ImportRow, JobOption } from './types';

const COLUMNS = [
  { header: 'Name', key: 'name' },
  { header: 'Email', key: 'email' },
  { header: 'Position', key: 'job' },
  { header: 'Phone', key: 'phone' },
  { header: 'City', key: 'city' },
  { header: 'Experience', key: 'experience' },
  { header: 'Current role', key: 'role' },
  { header: 'Current company', key: 'company' },
  { header: 'Can start in', key: 'notice' },
  { header: 'Skills', key: 'skills' },
] as const satisfies readonly { header: string; key: keyof ImportRow }[];

/** Made-up people. example.com belongs to nobody, so no real person can get an email. */
const PEOPLE: Omit<ImportRow, 'key' | 'job'>[] = [
  {
    name: 'Asha Verma',
    email: 'asha.verma@example.com',
    phone: '+91 90000 00001',
    city: 'Ahmedabad',
    experience: EXPERIENCE_BAND_LABELS['2_to_4'],
    role: 'Software developer',
    company: 'Sample Tech',
    notice: NOTICE_PERIOD_LABELS['30_days'],
    skills: 'JavaScript, React, Git',
  },
  {
    name: 'Rohan Das',
    email: 'rohan.das@example.com',
    phone: '+91 90000 00002',
    city: 'Pune',
    experience: EXPERIENCE_BAND_LABELS['5_plus'],
    role: 'Senior developer',
    company: 'Example Labs',
    notice: NOTICE_PERIOD_LABELS['60_days'],
    skills: 'Node.js, PostgreSQL, Docker',
  },
  {
    name: 'Meena Iyer',
    email: 'meena.iyer@example.com',
    phone: '+91 90000 00003',
    city: 'Chennai',
    experience: EXPERIENCE_BAND_LABELS.under_1,
    role: '',
    company: '',
    notice: NOTICE_PERIOD_LABELS.now,
    skills: 'Python, SQL, Communication',
  },
];

const toCell = (text: string) => (/[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text);

/** Saves a CSV that can be imported as it is. The API finds a position by its title, so it uses the open ones. */
export function downloadSampleFile(jobs: readonly JobOption[]) {
  const lines = PEOPLE.map((person, index) => {
    const row = { ...person, job: jobs.length ? jobs[index % jobs.length].title : 'Backend developer' };
    return COLUMNS.map(({ key }) => toCell(row[key])).join(',');
  });
  const text = [COLUMNS.map(({ header }) => header).join(','), ...lines].join('\r\n');
  // The first character tells Excel that the text is UTF-8.
  const url = URL.createObjectURL(new Blob([`\uFEFF${text}\r\n`], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'candidates-sample.csv';
  link.click();
  URL.revokeObjectURL(url);
}
