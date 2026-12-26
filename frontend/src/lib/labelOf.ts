/**
 * The label of a value from the API. The backend can be newer than this app, so a value without a label shows as
 * plain words ("work_task" is "Work task") and never breaks a page.
 */
export function labelOf(labels: Partial<Record<string, string>>, value: string): string {
  const words = value.replaceAll('_', ' ').toLowerCase();
  return labels[value] ?? words.charAt(0).toUpperCase() + words.slice(1);
}
