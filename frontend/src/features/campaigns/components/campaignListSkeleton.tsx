import { FiltersSkeleton, PillsSkeleton } from '@/components/skeletons';

import { CampaignCardSkeleton } from './campaignCard';

export const GRID_CLASSNAME = 'grid grid-cols-[repeat(auto-fit,minmax(min(24rem,100%),1fr))] gap-4';

export function CampaignCardsSkeleton({ count = 6 }: { count?: number }) {
  return (
    <div className={GRID_CLASSNAME} aria-hidden>
      {Array.from({ length: count }, (_, index) => (
        <CampaignCardSkeleton key={index} />
      ))}
    </div>
  );
}

/** The first load: search, order, status and cards. Put it inside a `LoadingRegion`. */
export function CampaignListSkeleton() {
  return (
    <div className="flex flex-col gap-4">
      <FiltersSkeleton fields={2} />
      <PillsSkeleton count={5} />
      <CampaignCardsSkeleton />
    </div>
  );
}
