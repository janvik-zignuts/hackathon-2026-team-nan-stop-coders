export const INTERVIEWER_ROLES = ['hr', 'domain', 'manager'] as const;
export const VOICES = ['warm', 'clear', 'calm', 'lively'] as const;
export const LANGUAGES = ['en-IN', 'hi-IN'] as const;

export type InterviewerRole = (typeof INTERVIEWER_ROLES)[number];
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
