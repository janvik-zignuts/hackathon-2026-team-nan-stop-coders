import type { ReactNode } from 'react';

import { PageHeader } from '@/components/pageHeader';

export function TopicsHeader({ actions }: { actions?: ReactNode }) {
  return (
    <PageHeader title="Discussion topics" description="The library that all organisations share." actions={actions} />
  );
}
