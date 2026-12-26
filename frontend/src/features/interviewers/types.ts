import type { InterviewerRole } from '@/lib/interviewerRole';

export const VOICES = ['warm', 'clear', 'calm', 'lively'] as const;
export const LANGUAGES = ['en-IN', 'hi-IN'] as const;

export type Voice = (typeof VOICES)[number];
export type Language = (typeof LANGUAGES)[number];

export type InterviewerDetails = {
  name: string;
  role: InterviewerRole;
  voice: Voice;
  language?: Language;
  instructions: string;
};

export type Interviewer = {
  id: string;
  draft: InterviewerDetails;
  published: InterviewerDetails | null;
  has_changes: boolean;
  version: number;
  published_at: string | null;
  updated_at: string;
};
