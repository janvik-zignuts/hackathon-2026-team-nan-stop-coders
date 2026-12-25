import type { Metadata } from 'next';

import { PageHeader } from '@/components/pageHeader';
import { InterviewComingSoon } from '@/features/candidates/components/interviewComingSoon';

export const metadata: Metadata = { title: 'Set up three computers' };

export default function ComputersPage() {
  return (
    <>
      <PageHeader title="Set up three computers" />
      <InterviewComingSoon />
    </>
  );
}
