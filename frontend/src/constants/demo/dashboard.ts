import type { DashboardSummary } from '@/features/dashboard/types';

export const DEMO_DASHBOARD: DashboardSummary = {
  statusCounts: [
    { status: 'added', count: 6 },
    { status: 'invited', count: 9 },
    { status: 'in_progress', count: 2 },
    { status: 'completed', count: 12 },
    { status: 'shortlisted', count: 5 },
    { status: 'on_hold', count: 3 },
    { status: 'rejected', count: 5 },
  ],
  openJobs: 3,
  draftJobs: 1,
  averageScore: 71,
  invitedCount: 36,
  finishedCount: 25,
  recentInterviews: [
    {
      candidateId: 'asha-shah',
      name: 'Asha Shah',
      jobTitle: 'Backend developer',
      finishedAt: '2026-12-25T11:20:00+05:30',
      score: 83,
      status: 'completed',
    },
    {
      candidateId: 'rohan-mehta',
      name: 'Rohan Mehta',
      jobTitle: 'Backend developer',
      finishedAt: '2026-12-24T16:05:00+05:30',
      score: 73,
      status: 'completed',
    },
    {
      candidateId: 'dev-rathod',
      name: 'Dev Rathod',
      jobTitle: 'Backend developer',
      finishedAt: '2026-12-23T14:40:00+05:30',
      score: 69,
      status: 'completed',
    },
  ],
};
