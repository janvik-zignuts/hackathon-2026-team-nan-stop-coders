import { PageHeader } from '@/components/pageHeader';
import { Badge } from '@/components/ui/badge';

/** The page title with the number of organisations, once it is known. */
export function OrganisationsHeader({ total }: { total?: number }) {
  return (
    <PageHeader
      title={
        <span className="flex items-center gap-3">
          Organisations
          <span aria-live="polite" className="flex">
            {total !== undefined && (
              <Badge variant="secondary">
                {total}
                <span className="sr-only"> in the list</span>
              </Badge>
            )}
          </span>
        </span>
      }
      description="Invite organisations and review requests to join."
    />
  );
}
