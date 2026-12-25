const MAX_FILE_BYTES = 10 * 1024 * 1024;
const FILE_TYPES = /\.(pdf|docx)$/i;

export const RESUME_FILE_ERROR = 'Choose a PDF or DOCX file of up to 10 MB.';

/** The API checks the content too. */
export const isResumeFile = (file: File) => FILE_TYPES.test(file.name) && file.size <= MAX_FILE_BYTES;

/** What the AI looks for in a resume, shown while it reads. */
export const READING_LABELS = ['Contact details', 'Experience', 'Skills', 'Profile links'] as const;
