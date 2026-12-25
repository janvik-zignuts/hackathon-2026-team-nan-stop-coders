import { FiltersSkeleton, LoadingRegion, PillsSkeleton } from '@/components/skeletons';
import { Skeleton } from '@/components/ui/skeleton';

/** For the Suspense boundary around `CampaignPeopleSection`. */
export function CampaignPeopleSkeleton() {
  return (
    <LoadingRegion label="Loading people…">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <PillsSkeleton count={2} />
        <Skeleton className="h-11 w-40 rounded-full" />
      </div>
      <div className="flex flex-col gap-4 rounded-xl bg-muted p-5">
        <FiltersSkeleton fields={2} />
        <PillsSkeleton count={5} />
      </div>
      <div className="flex flex-col gap-3">
        {Array.from({ length: 6 }, (_, index) => (
          <Skeleton key={index} className="h-17 rounded-xl" />
        ))}
      </div>
    </LoadingRegion>
  );
}
