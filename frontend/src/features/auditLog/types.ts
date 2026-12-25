/** One row of `GET /platform/audit-events`. */
export type AuditEvent = {
  id: string;
  /** Such as "payment.recorded". */
  action: string;
  /** The name at that time, `system` or `customer`. */
  actor_name: string;
  organisation_id: string | null;
  organisation_name: string | null;
  entity_type: string;
  entity_id: string;
  /** Free JSON. null when nothing was there. */
  before: unknown;
  after: unknown;
  created_at: string;
};

/** What the organisation filter needs from a row of `GET /platform/organisations`. */
export type OrganisationOption = { id: string; name: string; owner: { email: string } | null };
