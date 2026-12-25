export const MAX_RESUME_BYTES = 5 * 1024 * 1024;
const FILE_TYPES = /\.(pdf|docx)$/i;

/** Why the API would refuse the file, or an empty text. */
export function findResumeProblem(file: File): string {
  if (!FILE_TYPES.test(file.name)) return 'The resume must be a PDF or DOCX file.';
  if (file.size > MAX_RESUME_BYTES) return 'The resume is too large. The limit is 5 MB.';
  return '';
}
