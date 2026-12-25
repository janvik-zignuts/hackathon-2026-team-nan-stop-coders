import type { IllustrationName } from '@/components/illustration';

import type { Interviewer } from './types';

export const interviewerDisplay: Record<Interviewer, { name: string; role: string; illustration: IllustrationName }> = {
  hr: { name: 'Anaya', role: 'HR interviewer', illustration: 'avatar-anaya' },
  field: { name: 'Kabir', role: 'Field expert', illustration: 'avatar-kabir' },
  management: { name: 'Ritu', role: 'Management', illustration: 'avatar-ritu' },
};
