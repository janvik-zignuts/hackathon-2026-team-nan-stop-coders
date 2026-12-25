import type { Metadata } from 'next';

import { PageHeader } from '@/components/pageHeader';
import { ResumeBatchSection } from '@/features/candidates/components/resumeBatchSection';

export const metadata: Metadata = { title: 'Add several candidates' };

export default function NewCandidatesFromResumesPage() {
  return (
    <>
      <PageHeader
        backLink={{ href: '/candidates/new', label: 'Back to one candidate' }}
        title="Add several candidates"
        description="Upload the resumes for one position. AI fills in the details, and you check them before you save."
      />
      <ResumeBatchSection />
    </>
  );
}
