import { ClockIcon } from 'lucide-react';
import type { ComponentProps, ReactNode } from 'react';

import { EmptyState } from './emptyState';
import { PageHeader } from './pageHeader';

type ComingSoonProps = Pick<ComponentProps<typeof PageHeader>, 'title' | 'backLink'> & {
  /** What the page will do, and where to do it until then. */
  description: ReactNode;
  /** The way to a page that works today. */
  actions?: ReactNode;
};

/** The whole page of a feature that has no API yet. */
export const ComingSoon = ({ title, backLink, description, actions }: ComingSoonProps) => (
  <>
    <PageHeader title={title} backLink={backLink} />
    <EmptyState icon={<ClockIcon />} title="Coming soon" description={description} actions={actions} />
  </>
);
