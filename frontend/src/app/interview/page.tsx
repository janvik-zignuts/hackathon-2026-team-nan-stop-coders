import type { Metadata, Viewport } from 'next';

import { InterviewSection } from '@/features/interview/components/interviewSection';

export const metadata: Metadata = {
  title: 'Your interview',
  robots: { index: false, follow: false },
  referrer: 'no-referrer',
};

// The room keeps its controls clear of the notch and the home bar itself.
export const viewport: Viewport = { viewportFit: 'cover' };

export default function InterviewPage() {
  return <InterviewSection />;
}
