/**
 * The first part of the query keys that several campaign features share. Features do not import each other,
 * so one that changes another's data invalidates it by this root.
 */
export const CAMPAIGN_KEYS = {
  /** Every campaign list. */
  lists: ['campaigns', 'list'],
  /** Every campaign with its setup, for a change that can touch several. */
  details: ['campaigns', 'detail'],
  /** One campaign with its setup and `updated_at`, which every setup save must send back. */
  detail: (id: string) => ['campaigns', 'detail', id] as const,
  questions: (id: string) => ['campaign-questions', id] as const,
  /** Candidates, board and progress of one campaign. */
  people: (id: string) => ['campaign-people', id] as const,
  results: (id: string) => ['campaign-results', id] as const,
  /** One application: report, answers, ratings, notes, history. */
  application: (id: string) => ['application', id] as const,
  /** `GET /candidates`, `['candidates', …]` in the candidates feature. */
  candidates: ['candidates'],
  /** The dashboard and "what needs you". */
  dashboard: ['dashboard'],
} as const;
