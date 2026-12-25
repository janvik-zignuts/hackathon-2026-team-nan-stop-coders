import { LoadingRegion, PanelSkeleton, PillsSkeleton } from '@/components/skeletons';
import { Skeleton } from '@/components/ui/skeleton';

export function CampaignDetailSkeleton() {
  return (
    <LoadingRegion label="Loading the campaign…">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-3">
          <Skeleton className="h-4 w-36" />
          <Skeleton className="h-10 w-72 max-w-full" />
          <Skeleton className="h-4 w-56" />
        </div>
        <PillsSkeleton count={2} />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <PanelSkeleton rows={4} />
        <PanelSkeleton rows={5} />
      </div>
      <PanelSkeleton rows={3} />
      <PillsSkeleton count={2} />
    </LoadingRegion>
  );
}
