import { Panel } from '@/components/panel';
import { Skeleton } from '@/components/ui/skeleton';

/** The same grid and card shape as `TopicList`. */
export function TopicsSkeleton() {
  return (
    <div className="@container">
      <div className="grid gap-4 @2xl:grid-cols-2 @5xl:grid-cols-3">
        {Array.from({ length: 6 }, (_, index) => (
          <Panel as="div" key={index}>
            <div className="flex items-start justify-between gap-3">
              <div className="flex flex-1 flex-col gap-2">
                <Skeleton className="h-6 w-32" />
                <Skeleton className="h-7 w-full" />
              </div>
              <Skeleton className="size-18 rounded-full max-sm:size-14" />
            </div>
            <div className="flex flex-col gap-2">
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-4/5" />
            </div>
            <Skeleton className="h-4 w-48" />
            <div className="flex justify-end gap-2">
              <Skeleton className="h-11 w-24 rounded-full" />
              <Skeleton className="h-11 w-28 rounded-full" />
            </div>
          </Panel>
        ))}
      </div>
    </div>
  );
}
