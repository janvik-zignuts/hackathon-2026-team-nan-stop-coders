import type { Metadata } from 'next';

import { InterviewSection } from '@/features/interview/components/interviewSection';

export const metadata: Metadata = {
  title: 'Your interview',
  robots: { index: false, follow: false },
  referrer: 'no-referrer',
};

export default function InterviewPage() {
  return <InterviewSection />;
}
