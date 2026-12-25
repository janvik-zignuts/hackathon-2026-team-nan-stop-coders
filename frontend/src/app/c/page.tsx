import type { Metadata } from 'next';

import { SessionExchangeSection } from '@/features/candidatePortal/components/sessionExchangeSection';

export const metadata: Metadata = {
  title: 'Your application',
  // The personal link holds a secret: keep it out of search engines and out of the Referer header.
  robots: { index: false, follow: false },
  referrer: 'no-referrer',
};

export default function PersonalLinkPage() {
  return <SessionExchangeSection />;
}
