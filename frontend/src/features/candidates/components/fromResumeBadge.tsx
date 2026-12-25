'use client';

import { useWatch } from 'react-hook-form';

import { Badge } from '@/components/ui/badge';

import type { CandidateInput } from '../schema';
import type { ResumeDetails } from '../types';

/** Marks a detail that is still exactly what the resume says. Use inside FormProvider. */
export function FromResumeBadge({ name }: { name: keyof ResumeDetails }) {
  const [value, details] = useWatch<CandidateInput, [typeof name, 'resumeDetails']>({ name: [name, 'resumeDetails'] });
  if (!value || details?.[name] !== value) return null;
  return <Badge variant="sun">From resume</Badge>;
}
