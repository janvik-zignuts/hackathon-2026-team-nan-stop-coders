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

export type DashboardSummary = {
  has_campaigns: boolean;
  /** Different jobs in open campaigns. */
  open_jobs: number;
  open_campaigns: number;
  draft_campaigns: number;
  /** Applications: someone who applied for two jobs counts twice. */
  candidates: number;
  on_hold: number;
  stages: Record<Stage, number>;
  /** The newest 5. Empty for people who cannot see candidates. */
  recent_interviews: RecentInterview[];
  /** What waits for the signed-in person. The list itself comes from `/home/actions`. */
  actions: { total: number };
  /** null for people who cannot see all candidates. */
  credits_left: number | null;
};
