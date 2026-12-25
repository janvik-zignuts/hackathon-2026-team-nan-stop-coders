import { notConnected } from '@/lib/api/notConnected';

import type { DecisionInput } from '../schema';
import type { Comparison, Report, Transcript } from '../types';

type RequestOptions = { signal?: AbortSignal };

export type SaveDecisionVariables = { candidateId: string; input: DecisionInput };

type ReportsService = {
  detail: (candidateId: string, options?: RequestOptions) => Promise<Report>;
  /** null when the report exists but its transcript does not. */
  transcript: (candidateId: string, options?: RequestOptions) => Promise<Transcript | null>;
  comparison: (options?: RequestOptions) => Promise<Comparison>;
  saveDecision: (variables: SaveDecisionVariables) => Promise<Report>;
};

// The backend has no endpoints for this yet. Answers, marks and decisions are on the candidate's campaign profile.
export const reportsService: ReportsService = {
  detail: notConnected,
  transcript: notConnected,
  comparison: notConnected,
  saveDecision: notConnected,
};
