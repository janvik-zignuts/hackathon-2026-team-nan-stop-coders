import { FiltersSkeleton, LoadingRegion, PanelSkeleton, StatsSkeleton } from '@/components/skeletons';

export function ResultsShapes() {
  return (
    <>
      <StatsSkeleton count={3} className="xl:grid-cols-3" />
      <div className="grid gap-4 lg:grid-cols-2">
        <PanelSkeleton rows={5} />
        <PanelSkeleton rows={5} />
      </div>
    </>
  );
}

/** For the Suspense boundary around `CampaignResultsSection`. */
export function CampaignResultsSkeleton() {
  return (
    <LoadingRegion label="Loading the results…">
      <div className="rounded-xl bg-muted p-5">
        <FiltersSkeleton fields={3} />
      </div>
      <ResultsShapes />
    </LoadingRegion>
  );
}
