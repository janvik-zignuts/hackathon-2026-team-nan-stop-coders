import { Panel } from '@/components/panel';
import { DetailsSkeleton } from '@/components/skeletons';
import { Skeleton } from '@/components/ui/skeleton';

function Stat({ hasButton = false }: { hasButton?: boolean }) {
  return (
    <Panel as="div">
      <div className="flex items-center gap-3">
        <Skeleton className="size-9 rounded-full" />
        <Skeleton className="h-4 w-28" />
      </div>
      <div className="flex flex-1 flex-col gap-1">
        <Skeleton className="h-10.5 w-20" />
        <Skeleton className="h-5 w-full" />
        {hasButton && <Skeleton className="mt-auto h-11 w-full rounded-full" />}
      </div>
    </Panel>
  );
}

/** The same sections, grids and card heights as `OverviewView`. */
export function OverviewSkeleton() {
  return (
    <div className="@container flex flex-col gap-8">
      {[true, false].map((hasButton) => (
        <div key={String(hasButton)} className="flex flex-col gap-4">
          <Skeleton className="h-7 w-48" />
          <div className="grid gap-4 @xl:grid-cols-2 @5xl:grid-cols-4">
            {Array.from({ length: 4 }, (_, index) => (
              <Stat key={index} hasButton={hasButton} />
            ))}
          </div>
        </div>
      ))}
      <div className="grid gap-4 @3xl:grid-cols-2">
        <Panel as="div">
          <Skeleton className="h-7 w-36" />
          <DetailsSkeleton rows={3} />
        </Panel>
        <Stat />
      </div>
    </div>
  );
}
