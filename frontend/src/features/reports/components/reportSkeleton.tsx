import { Panel } from '@/components/panel';
import { LoadingRegion, PanelSkeleton } from '@/components/skeletons';
import { SplitLayout } from '@/components/splitLayout';
import { Skeleton } from '@/components/ui/skeleton';

/** The report while it loads: name, next action, tabs and the overview. */
export function ReportSkeleton() {
  return (
    <LoadingRegion label="Loading the report…">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-3">
          <Skeleton className="h-4 w-36" />
          <Skeleton className="h-9 w-56" />
          <Skeleton className="h-4 w-64 max-w-full" />
        </div>
        <Skeleton className="h-11 w-32 rounded-full" />
      </div>
      <Panel as="div" tone="mint" className="flex-row flex-wrap items-center justify-between">
        <div className="flex flex-col gap-2">
          <Skeleton className="h-4 w-20" />
          <Skeleton className="h-6 w-56 max-w-full" />
        </div>
        <Skeleton className="h-11 w-40 rounded-full" />
      </Panel>
      <div className="flex gap-6 overflow-hidden border-b pb-3">
        {['w-20', 'w-20', 'w-16', 'w-14', 'w-16'].map((width, index) => (
          <Skeleton key={index} className={`h-5 shrink-0 ${width}`} />
        ))}
      </div>
      <SplitLayout>
        <div className="flex min-w-0 flex-col gap-6">
          <Panel as="div" tone="mint" className="flex-row flex-wrap items-center gap-6">
            <Skeleton className="size-37 rounded-full" />
            <div className="flex flex-1 flex-col gap-2">
              <Skeleton className="h-6 w-40" />
              <Skeleton className="h-4 w-full" />
            </div>
          </Panel>
          <PanelSkeleton rows={3} />
          <PanelSkeleton rows={4} />
        </div>
        <PanelSkeleton rows={7} />
      </SplitLayout>
    </LoadingRegion>
  );
}
