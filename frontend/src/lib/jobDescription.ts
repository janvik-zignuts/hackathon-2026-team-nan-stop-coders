/** The team's own rule. The backend asks for less: 40 characters, and only before publishing. */
export const MIN_DESCRIPTION_WORDS = 40;

/** Loose signs, such as the dashes of a list, are not words. */
export const countWords = (text: string) => text.split(/\s+/).filter((word) => /[\p{L}\p{N}]/u.test(word)).length;

/** What is wrong with a job description, or undefined when it can be saved. */
export function findDescriptionProblem(text: string): string | undefined {
  const words = countWords(text);
  if (!words) return `Write the job description, in at least ${MIN_DESCRIPTION_WORDS} words.`;
  if (words >= MIN_DESCRIPTION_WORDS) return undefined;
  return `Write at least ${MIN_DESCRIPTION_WORDS} words. Add ${MIN_DESCRIPTION_WORDS - words} more.`;
}
