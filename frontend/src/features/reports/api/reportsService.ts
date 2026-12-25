import { DEMO_COMPARISON, DEMO_REPORTS, DEMO_TRANSCRIPTS, DEMO_WAITING_FOR_SCORE } from '@/constants/demo/reports';
import { ApiError } from '@/lib/api/errors';
import { demoResponse } from '@/lib/demo/demoResponse';

import type { DecisionInput } from '../schema';
import type { Comparison, Report, Transcript } from '../types';

type RequestOptions = { signal?: AbortSignal };

export type SaveDecisionVariables = { candidateId: string; input: DecisionInput };

// Demo data until the API is ready. Changes last until the page is reloaded.
let reports = DEMO_REPORTS;

function findReport(candidateId: string): Report {
  const report = reports.find((item) => item.candidateId === candidateId);
  if (report) return report;
  if (DEMO_WAITING_FOR_SCORE.includes(candidateId)) throw new ApiError(409, 'This interview is not scored yet.');
  throw new ApiError(404, 'This report was not found.');
}

export const reportsService = {
  detail: async (candidateId: string, options?: RequestOptions): Promise<Report> =>
    demoResponse(findReport(candidateId), options),

  /** null when the report exists but its transcript does not. */
  transcript: async (candidateId: string, options?: RequestOptions): Promise<Transcript | null> => {
    const { candidateId: id } = findReport(candidateId);
    return demoResponse(DEMO_TRANSCRIPTS.find((item) => item.candidateId === id) ?? null, options);
  },

  comparison: (options?: RequestOptions): Promise<Comparison> => demoResponse(DEMO_COMPARISON, options),

  saveDecision: async ({ candidateId, input }: SaveDecisionVariables): Promise<Report> => {
    const report = { ...findReport(candidateId), decision: { value: input.decision, note: input.note } };
    reports = reports.map((item) => (item.candidateId === candidateId ? report : item));
    return demoResponse(report);
  },
};
