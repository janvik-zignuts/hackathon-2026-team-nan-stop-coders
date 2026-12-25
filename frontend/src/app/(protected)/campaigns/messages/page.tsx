import type { Metadata } from 'next';
import { Suspense } from 'react';

import { MessagesSection } from '@/features/campaigns/components/messagesSection';

export const metadata: Metadata = { title: 'Messages' };

export default function MessagesPage() {
  return (
    // The filters are read from the URL.
    <Suspense fallback={<p role="status">Loading…</p>}>
      <MessagesSection />
    </Suspense>
  );
}
