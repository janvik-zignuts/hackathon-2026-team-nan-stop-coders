import type { Metadata } from 'next';
import { Suspense } from 'react';

import { QuestionSection } from '@/features/templates/components/questionSection';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Edit a question' };

export default function EditQuestionPage({ params }: PageProps<'/templates/questions/[questionId]'>) {
  return (
    <Suspense fallback={<p role="status">Loading the question…</p>}>
      <RouteGuard rule={{ permissions: ['templates.update'] }}>
        <QuestionEntry params={params} />
      </RouteGuard>
    </Suspense>
  );
}

async function QuestionEntry({ params }: Pick<PageProps<'/templates/questions/[questionId]'>, 'params'>) {
  const { questionId } = await params;
  return <QuestionSection questionId={questionId} />;
}
