'use client';

import { ProgressBar } from '@/components/progressBar';
import { Badge } from '@/components/ui/badge';

import { useOrganisationOverview } from '../api/hooks/useOrganisationOverview';

/** Credits in the side menu. Shows nothing until they are known: the menu works without them. */
export function CreditsSummary() {
  const { data } = useOrganisationOverview();
  if (!data) return null;
  const { total, used } = data.credits;
  const left = total - used;
  return (
    <div className="flex flex-col gap-2 tabular-nums">
      <strong>{left} credits left</strong>
      <ProgressBar value={(left / total) * 100} label="Credits left" />
      <span className="text-sm text-muted-foreground">
        {used} of {total} used
      </span>
    </div>
  );
}

/** Credits in the header on phones. */
export function CreditsBadge() {
  const { data } = useOrganisationOverview();
  if (!data) return null;
  return (
    <Badge variant="secondary" className="tabular-nums">
      {data.credits.total - data.credits.used} credits left
    </Badge>
  );
}
