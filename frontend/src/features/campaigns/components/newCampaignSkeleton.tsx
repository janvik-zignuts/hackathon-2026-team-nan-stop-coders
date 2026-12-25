import { FormSkeleton } from '@/components/skeletons';

/** Put it inside a `LoadingRegion`. */
export function NewCampaignSkeleton() {
  return (
    <div className="max-w-xl">
      <FormSkeleton fields={1} />
    </div>
  );
}
