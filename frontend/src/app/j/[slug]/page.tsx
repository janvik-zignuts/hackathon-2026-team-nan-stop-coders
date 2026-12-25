import type { Metadata } from 'next';
import { Suspense } from 'react';

import { ApplySection } from '@/features/candidatePortal/components/applySection';

export const metadata: Metadata = { title: 'Apply' };

type PageParams = Pick<PageProps<'/j/[slug]'>, 'params'>;

export default function ApplyRoute({ params }: PageParams) {
  return (
    <Suspense
      fallback={
        <p role="status" className="p-8 text-center">
          Loading…
        </p>
      }
    >
      <ApplyEntry params={params} />
    </Suspense>
  );
}

async function ApplyEntry({ params }: PageParams) {
  const { slug } = await params;
  return <ApplySection slug={slug} />;
}
