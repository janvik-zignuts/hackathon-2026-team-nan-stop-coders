import type { Metadata } from 'next';
import Link from 'next/link';

import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';
import { NewCandidateSection } from '@/features/candidates/components/newCandidateSection';

export const metadata: Metadata = { title: 'Add a candidate' };

export default function NewCandidatePage() {
  return (
    <>
      <PageHeader
        backLink={{ href: '/candidates', label: 'Back to candidates' }}
        title="Add a candidate"
        description="Upload the resume and AI fills in the details. You review them, then save."
        actions={
          <Button variant="outline" nativeButton={false} render={<Link href="/candidates/new/resumes" />}>
            Add several resumes
          </Button>
        }
      />
      <NewCandidateSection />
    </>
  );
}
