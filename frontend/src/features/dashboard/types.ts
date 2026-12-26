import type { WaitingItem } from '@/components/waitingList';
import type { Stage } from '@/lib/candidateStage';

// The API's own shapes (snake_case), so nothing is renamed on the way in.

export type InterviewState = 'open' | 'dropped' | 'needs_team' | 'submitted';

export type RecentInterview = {
  application_id: string;
  campaign_id: string;
  campaign_name: string;
  job_title: string;
  candidate_name: string;
  state: InterviewState;
  started_at: string;
  submitted_at: string | null;
};

/** The filters change `candidates`, `on_hold`, `stages` and `recent_interviews`. */
export type DashboardSummary = {
  has_campaigns: boolean;
  /** Different jobs in open campaigns. */
  open_jobs: number;
  open_campaigns: number;
  draft_campaigns: number;
  /** Applications: someone who applied for two jobs counts twice. */
  candidates: number;
  on_hold: number;
  stages: Partial<Record<Stage, number>>;
  /** The newest 5. Empty for people who cannot see candidates. */
  recent_interviews: RecentInterview[];
  /** What waits for the signed-in person: the first 5, and how many there are. Filters do not change it. */
  actions: { items: WaitingItem[]; total: number };
  /** null for people who cannot see all candidates. */
  credits_left: number | null;
};

/** What the filter needs from an entry of `GET /jobs`. */
export type JobOption = { id: string; title: string };
