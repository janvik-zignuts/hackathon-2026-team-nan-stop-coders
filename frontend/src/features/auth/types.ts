/** The login page a person uses. The API refuses an account that belongs to the other one. */
export type LoginPortal = 'platform' | 'organisation';

/** Answer of `POST /organisations/register`. */
export type OrganisationRegistered = {
  set_password_link: string;
  /** ISO 8601, with a time zone. */
  expires_at: string;
  email_sent: boolean;
};

/** Answer of `POST /invites/preview`. */
export type InvitePreview = {
  organisation_name: string;
  email: string;
  /** The admin's name, given at registration or in the platform invite. null for a team invite. */
  name: string | null;
  role_name: string;
  /** This person will own the organisation. */
  is_owner: boolean;
  /** Ask for the existing password instead of a name and a new one. */
  has_account: boolean;
  /** ISO 8601, with a time zone. */
  expires_at: string;
};
