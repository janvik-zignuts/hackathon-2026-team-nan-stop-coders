'use client';

import { useQueryStates, type inferParserType } from 'nuqs';

import { transcriptSearchParams } from './searchParams';

export type TranscriptFilters = inferParserType<typeof transcriptSearchParams>;

export function useTranscriptFilters() {
  const [filters, setParams] = useQueryStates(transcriptSearchParams, { history: 'replace' });
  return {
    filters,
    setFilters: (patch: Partial<TranscriptFilters>) => void setParams(patch),
    reset: () => void setParams(null),
  };
}
