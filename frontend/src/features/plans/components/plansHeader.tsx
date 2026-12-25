import type { ReactNode } from 'react';

import { PageHeader } from '@/components/pageHeader';

export function PlansHeader({ actions }: { actions: ReactNode }) {
  return (
    <PageHeader
      title="Plans and credits"
      description="1 credit is 1 interview. It is used when the candidate starts."
      actions={actions}
    />
  );
}
