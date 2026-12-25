import type { Metadata } from 'next';

import { DiscussionSetupSection } from '@/features/discussions/components/discussionSetupSection';

export const metadata: Metadata = { title: 'Set up a group discussion' };

export default function DiscussionsPage() {
  return <DiscussionSetupSection />;
}
