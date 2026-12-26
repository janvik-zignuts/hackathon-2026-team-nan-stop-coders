import { FormSkeleton, LoadingRegion } from '@/components/skeletons';
import { Skeleton } from '@/components/ui/skeleton';

/** The loading placeholder of the setup of a campaign or an opening: the title, the steps and one form. */
export function CampaignSetupSkeleton({ label = 'Loading the campaign setup…' }: { label?: string }) {
  return (
    <LoadingRegion label={label}>
      <div className="flex flex-col gap-3">
        <Skeleton className="h-4 w-36" />
        <Skeleton className="h-10 w-72 max-w-full" />
        <Skeleton className="h-4 w-56" />
      </div>
      <div className="@container/setup">
        <div className="grid gap-8 @4xl/setup:grid-cols-[16rem_minmax(0,1fr)]">
          <div className="flex flex-col gap-3">
            <Skeleton className="h-4 w-32" />
            <Skeleton className="h-3.5 rounded-full" />
            <Skeleton className="h-12 rounded-lg @4xl/setup:hidden" />
            {Array.from({ length: 5 }, (_, index) => (
              <Skeleton key={index} className="hidden h-12 rounded-full @4xl/setup:block" />
            ))}
          </div>
          <div className="flex flex-col gap-6">
            <Skeleton className="h-7 w-56" />
            <FormSkeleton fields={5} />
          </div>
        </div>
      </div>
    </LoadingRegion>
  );
}
