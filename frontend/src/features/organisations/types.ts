export const ORGANISATION_STATUSES = ['pending', 'invited', 'active', 'inactive', 'rejected'] as const;

export type OrganisationStatus = (typeof ORGANISATION_STATUSES)[number];

/** One row of `GET /platform/organisations`. */
export type Organisation = {
  id: string;
  name: string;
  industry: string;
  status: OrganisationStatus;
  join_method: 'request' | 'platform_invite';
  /** Null while an invited owner has not joined yet. */
  owner: { name: string; email: string } | null;
  created_at: string;
};

export type OrganisationPage = { items: Organisation[]; total: number; page: number; page_size: number };

/** An owner's invite link. It is shown only once: the backend does not keep it. */
export type OwnerInviteLink = {
  invite_link: string;
  expires_at: string;
  email_sent: boolean;
};

/** Answer of `POST /platform/organisations/invite`. */
export type OrganisationInvite = OwnerInviteLink & { organisation_id: string };
