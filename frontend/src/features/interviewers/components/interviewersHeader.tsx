import type { ReactNode } from 'react';

import { PageHeader } from '@/components/pageHeader';

export function InterviewersHeader({ actions }: { actions?: ReactNode }) {
  return (
    <PageHeader
      title="AI interviewers"
      description="All organisations share them. Edit a draft, then publish it."
      actions={actions}
    />
  );
}
