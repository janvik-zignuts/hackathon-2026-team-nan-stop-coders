/** Answer of `POST /invites/preview`. */
export type InvitePreview = {
  organisation_name: string;
  email: string;
  role_name: string;
  /** This person will own the organisation. */
  is_owner: boolean;
  /** Ask for the existing password instead of a name and a new one. */
  has_account: boolean;
  /** ISO 8601, with a time zone. */
  expires_at: string;
};
