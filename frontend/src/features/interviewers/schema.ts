import * as z from 'zod';

import { INTERVIEWER_ROLES } from '@/lib/interviewerRole';

import { LANGUAGES, VOICES, type InterviewerDetails } from './types';

export const interviewerSchema = z.object({
  name: z.string().trim().min(1, 'Enter a name.').max(120, 'Use 120 characters or fewer.'),
  role: z.enum(INTERVIEWER_ROLES, 'Choose a role.'),
  voice: z.enum(VOICES, 'Choose a voice.'),
  language: z.enum(LANGUAGES, 'Choose a language.'),
  instructions: z.string().trim().min(10, 'Use at least 10 characters.').max(5000, 'Use 5000 characters or fewer.'),
});

export type InterviewerInput = z.infer<typeof interviewerSchema>;
export const interviewerFields = interviewerSchema.keyof().options;

export const NEW_INTERVIEWER: InterviewerInput = {
  name: '',
  role: 'hr',
  voice: 'warm',
  language: 'en-IN',
  instructions: '',
};

export const toInterviewerInput = ({ name, role, voice, language, instructions }: InterviewerDetails) => ({
  name,
  role,
  voice,
  language: language ?? NEW_INTERVIEWER.language,
  instructions,
});
