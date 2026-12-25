import { SplitLayout } from '@/components/splitLayout';
import { FormSkeleton, PanelSkeleton, PillsSkeleton } from '@/components/skeletons';
import { Panel } from '@/components/panel';
import { Skeleton } from '@/components/ui/skeleton';

/** The picker, the draft form and the panel beside it. */
export function InterviewersSkeleton() {
  return (
    <>
      <PillsSkeleton />
      <SplitLayout>
        <Panel as="div">
          <Skeleton className="h-6 w-24" />
          <FormSkeleton fields={5} />
        </Panel>
        <PanelSkeleton rows={5} />
      </SplitLayout>
    </>
  );
}
