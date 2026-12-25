import { QUESTION_TYPES, type CodeLanguage, type Difficulty, type InterviewerRole, type QuestionType } from './types';

export const TYPE_DISPLAY: Record<QuestionType, { label: string; description: string }> = {
  choice: { label: 'Multiple choice', description: 'People pick one answer. Marked automatically.' },
  written: { label: 'Written answer', description: 'People answer in their own words.' },
  case: { label: 'Case', description: 'People explain how they would handle a situation.' },
  code: { label: 'Coding', description: 'People write a small program.' },
};

export const TYPE_OPTIONS = QUESTION_TYPES.map((value) => ({ value, label: TYPE_DISPLAY[value].label }));

export const LANGUAGE_LABELS: Record<CodeLanguage, string> = {
  python: 'Python',
  javascript: 'JavaScript',
  java: 'Java',
  cpp: 'C++',
};

export const ROLE_LABELS: Record<InterviewerRole, string> = {
  hr: 'HR interviewer',
  domain: 'Field expert',
  manager: 'Management',
  technical: 'Technical expert',
  culture: 'Team and culture',
};

export const DIFFICULTY_LABELS: Record<Difficulty, string> = { easy: 'Easy', medium: 'Medium', hard: 'Hard' };

export const countOf = (count: number, one: string, many = `${one}s`) => `${count} ${count === 1 ? one : many}`;
