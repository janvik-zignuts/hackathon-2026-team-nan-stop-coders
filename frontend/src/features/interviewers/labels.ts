import type { IllustrationName } from '@/components/illustration';

import type { InterviewerRole, Language, Voice } from './types';

export const ROLE_DISPLAY: Record<InterviewerRole, { label: string; picture: IllustrationName }> = {
  hr: { label: 'HR interviewer', picture: 'avatar-anaya' },
  domain: { label: 'Field expert', picture: 'avatar-kabir' },
  manager: { label: 'Management', picture: 'avatar-ritu' },
};

export const VOICE_LABELS: Record<Voice, string> = { warm: 'Warm', clear: 'Clear', calm: 'Calm', lively: 'Lively' };

export const LANGUAGE_LABELS: Record<Language, string> = { 'en-IN': 'English (India)', 'hi-IN': 'Hindi' };
