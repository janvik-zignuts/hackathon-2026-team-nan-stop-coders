import type { ImportRow, OpenJob } from './types';

export type ImportIssue = { label: string; fix: string };

const clean = (text: string) => text.trim().toLowerCase();

/** Why a row cannot be saved yet, or null when it is ready. Only the first problem is shown. */
export function getImportIssue(
  row: ImportRow,
  rows: readonly ImportRow[],
  existingEmails: readonly string[],
  jobs: readonly OpenJob[],
): ImportIssue | null {
  const email = clean(row.email);
  if (!row.name.trim()) return { label: 'Needs a name', fix: 'Add their full name.' };
  if (!/^\S+@\S+\.\S+$/.test(email)) return { label: 'Needs an email', fix: 'Add a full email.' };
  if (existingEmails.includes(email)) return { label: 'Already added', fix: 'Will be skipped.' };
  if (rows.some((other) => other.key < row.key && clean(other.email) === email)) {
    return { label: 'Same email twice', fix: 'Change it, or it is skipped.' };
  }
  if (!jobs.some(({ title }) => title === row.job))
    return { label: 'Position not found', fix: 'Choose an open position.' };
  return null;
}
