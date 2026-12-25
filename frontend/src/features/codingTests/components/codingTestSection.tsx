'use client';

import Link from 'next/link';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';
import { Can } from '@/lib/rbac/can';

import { useSaveCodingTest } from '../api/hooks/useSaveCodingTest';
import { useTestRecipients } from '../api/hooks/useTestRecipients';
import { useTestProblems } from '../useTestProblems';
import { CodingTestForm } from './codingTestForm';
import { SendTestPanel } from './sendTestPanel';
import { TestProblemList } from './testProblemList';

export function CodingTestSection() {
  const { data, error, refetch, setProblemIds } = useTestProblems();
  const recipients = useTestRecipients();
  const saveTest = useSaveCodingTest();

  return (
    <>
      <PageHeader
        backLink={{ href: '/templates/coding', label: 'Back to coding problems' }}
        title="Set up a coding test"
        description={data && `${data.test.jobTitle}. Every candidate for this position gets the same test.`}
      />
      <AsyncContent data={data} error={error} onRetry={refetch} loadingLabel="Loading the coding test…">
        {({ test, chosen }) =>
          chosen.length ? (
            <CodingTestForm
              problems={chosen}
              defaultValues={{
                name: test.name,
                limitMinutes: String(test.limitMinutes),
                linkDays: String(test.linkDays),
                languages: test.languages,
                allowsExtraTime: test.allowsExtraTime,
                allowsHints: test.allowsHints,
              }}
              onSubmit={saveTest.mutateAsync}
              aside={
                <Can permissions={['candidates.invite']}>
                  <AsyncContent
                    data={recipients.data}
                    error={recipients.error}
                    onRetry={() => void recipients.refetch()}
                    loadingLabel="Loading candidates…"
                  >
                    {(people) => <SendTestPanel recipients={people} />}
                  </AsyncContent>
                </Can>
              }
            >
              <TestProblemList problems={chosen} onChange={setProblemIds} />
            </CodingTestForm>
          ) : (
            <EmptyState
              title="No problems picked yet"
              description="Two or three problems suit a 45 minute test."
              actions={
                <Button nativeButton={false} render={<Link href="/templates/coding" />}>
                  Pick problems
                </Button>
              }
            />
          )
        }
      </AsyncContent>
    </>
  );
}
