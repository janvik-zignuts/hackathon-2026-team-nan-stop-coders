import type { Metadata } from 'next';

import { ComingSoon } from '@/components/comingSoon';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Edit a question' };

export default function EditQuestionPage() {
  return (
    <RouteGuard rule={{ permissions: ['templates.update'] }}>
      <ComingSoon title="Edit a question" description="You will change the questions of a template here." />
    </RouteGuard>
  );
}
