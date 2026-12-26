/** What the backend can offer for code: `CodeLanguage` in questions/constants.py. */
export const CODE_LANGUAGES = ['python', 'javascript', 'java', 'cpp'] as const;
export type CodeLanguage = (typeof CODE_LANGUAGES)[number];

export const languageNames: Record<CodeLanguage, string> = {
  python: 'Python',
  javascript: 'JavaScript',
  java: 'Java',
  cpp: 'C++',
};
