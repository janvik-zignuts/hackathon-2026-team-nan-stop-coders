import type { Metadata } from 'next';
import { Suspense } from 'react';

import { BrandLoader } from '@/components/brandLoader';
import { NotAuthorizedView } from '@/features/auth/components/notAuthorizedView';
import { safeReturnPath } from '@/lib/auth/safeReturnPath';

export const metadata: Metadata = { title: 'Not authorized' };

export default function NotAuthorizedPage({ searchParams }: PageProps<'/not-authorized'>) {
  return (
    <Suspense fallback={<BrandLoader />}>
      <NotAuthorized searchParams={searchParams} />
    </Suspense>
  );
}

async function NotAuthorized({ searchParams }: Pick<PageProps<'/not-authorized'>, 'searchParams'>) {
  const { from } = await searchParams;
  return <NotAuthorizedView from={safeReturnPath(typeof from === 'string' ? from : null)} />;
}
