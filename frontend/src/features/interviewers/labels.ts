import type { IllustrationName } from '@/components/illustration';
import { interviewerRoleLabels, type InterviewerRole } from '@/lib/interviewerRole';

import type { Language, Voice } from './types';

/** There are three pictures, so two roles share one, as in the interview room. */
export const ROLE_DISPLAY: Record<InterviewerRole, { label: string; picture: IllustrationName }> = {
  hr: { label: interviewerRoleLabels.hr, picture: 'avatar-anaya' },
  domain: { label: interviewerRoleLabels.domain, picture: 'avatar-kabir' },
  manager: { label: interviewerRoleLabels.manager, picture: 'avatar-ritu' },
  technical: { label: interviewerRoleLabels.technical, picture: 'avatar-kabir' },
  culture: { label: interviewerRoleLabels.culture, picture: 'avatar-anaya' },
};

export const VOICE_LABELS: Record<Voice, string> = { warm: 'Warm', clear: 'Clear', calm: 'Calm', lively: 'Lively' };

export const LANGUAGE_LABELS: Record<Language, string> = { 'en-IN': 'English (India)', 'hi-IN': 'Hindi' };
