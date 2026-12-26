import { LoadingRegion } from '@/components/skeletons';
import { Skeleton } from '@/components/ui/skeleton';

export function ComparisonSkeleton() {
  return (
    <LoadingRegion label="Loading the comparison…">
      <div className="flex flex-col gap-3">
        <Skeleton className="h-9 w-64 max-w-full" />
        <Skeleton className="h-4 w-80 max-w-full" />
      </div>
      <Skeleton className="h-96 rounded-xl" />
    </LoadingRegion>
  );
}
