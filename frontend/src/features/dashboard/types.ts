import type { CandidateStatus } from '@/lib/candidateStatus';

export type RecentInterview = {
  candidateId: string;
  name: string;
  jobTitle: string;
  /** ISO time */
  finishedAt: string;
  /** Out of 100 */
  score: number;
  status: CandidateStatus;
};

export type DashboardSummary = {
  statusCounts: { status: CandidateStatus; count: number }[];
  openJobs: number;
  draftJobs: number;
  /** Out of 100 */
  averageScore: number;
  invitedCount: number;
  finishedCount: number;
  recentInterviews: RecentInterview[];
};
