import type { Metadata } from 'next';
import { Suspense } from 'react';

import { OrganisationDetailSkeleton } from '@/features/organisations/components/organisationDetailSkeleton';
import { OrganisationDetailSection } from '@/features/organisations/components/organisationDetailSection';

export const metadata: Metadata = { title: 'Organisation' };

type PageParams = Pick<PageProps<'/admin/organisations/[id]'>, 'params'>;

export default function AdminOrganisationPage({ params }: PageParams) {
  return (
    // The ID and the page of the credit history are read from the URL.
    <Suspense fallback={<OrganisationDetailSkeleton />}>
      <OrganisationEntry params={params} />
    </Suspense>
  );
}

async function OrganisationEntry({ params }: PageParams) {
  const { id } = await params;
  return <OrganisationDetailSection organisationId={id} />;
}
