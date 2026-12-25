'use client';

import { XIcon } from 'lucide-react';

import { Button } from '@/components/ui/button';

import { useOrganisationName } from '../api/hooks/useOrganisationName';

/** Says that the lists show one organisation only, with the way back to all of them. */
export function OrganisationFilterNotice({ organisationId, onClear }: { organisationId: string; onClear: () => void }) {
  const { data: name } = useOrganisationName(organisationId);

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-muted px-4 py-2">
      <p role="status" className="min-w-0 wrap-break-word">
        Showing only <strong>{name ?? 'one organisation'}</strong>.
      </p>
      <Button type="button" variant="outline" onClick={onClear}>
        <XIcon aria-hidden />
        Show all organisations
      </Button>
    </div>
  );
}
