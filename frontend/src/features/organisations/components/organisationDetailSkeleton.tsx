import { LoadingRegion, PanelSkeleton, StatsSkeleton } from '@/components/skeletons';
import { Panel } from '@/components/panel';
import { TextLink } from '@/components/textLink';
import { Skeleton } from '@/components/ui/skeleton';

/** The details page while it loads: the same header, figures, tabs and panels. */
export function OrganisationDetailSkeleton() {
  return (
    <>
      <TextLink href="/admin/organisations" className="-mb-4 self-start">
        Back to organisations
      </TextLink>
      <LoadingRegion label="Loading the organisation…">
        <Panel as="div" className="flex-row flex-wrap items-center justify-between">
          <div className="flex items-center gap-4">
            <Skeleton className="size-14 rounded-full" />
            <div className="flex flex-col gap-2">
              <Skeleton className="h-8 w-48" />
              <Skeleton className="h-4 w-64 max-w-full" />
            </div>
          </div>
          <div className="flex flex-wrap gap-3">
            {['w-32', 'w-36', 'w-32'].map((width, index) => (
              <Skeleton key={index} className={`h-11 rounded-full ${width}`} />
            ))}
          </div>
        </Panel>
        <StatsSkeleton count={3} className="sm:grid-cols-3 xl:grid-cols-3" />
        <div className="flex gap-6 border-b pb-3">
          {['w-20', 'w-24', 'w-16', 'w-16'].map((width, index) => (
            <Skeleton key={index} className={`h-5 ${width}`} />
          ))}
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <PanelSkeleton rows={6} />
          <PanelSkeleton rows={3} />
        </div>
      </LoadingRegion>
    </>
  );
}
