import type { Metadata } from 'next';

import { PageHeader } from '@/components/pageHeader';
import { NewCandidateSection } from '@/features/candidates/components/newCandidateSection';

export const metadata: Metadata = { title: 'Add a candidate' };

export default function NewCandidatePage() {
  return (
    <>
      <PageHeader
        backLink={{ href: '/candidates', label: 'Back to candidates' }}
        title="Add a candidate"
        description="Upload the resume and AI fills in the details. You review them, then save."
      />
      <NewCandidateSection />
    </>
  );
}
