'use client';

import { usePaymentsParams } from '../usePaymentsParams';
import { OrganisationFilterNotice } from './organisationFilterNotice';

/** Shows only when the page was opened for one organisation, from its details. */
export function OrganisationFilter() {
  const { params, setFilters } = usePaymentsParams();
  if (!params.organisation_id) return null;

  return (
    <OrganisationFilterNotice
      organisationId={params.organisation_id}
      onClear={() => setFilters({ organisation_id: null })}
    />
  );
}
