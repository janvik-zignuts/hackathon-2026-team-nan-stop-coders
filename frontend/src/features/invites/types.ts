/** Answer of `GET /invites/{token}`. Change this to match the backend's schema. */
export type Invite = {
  candidate_name: string;
  job_title: string;
  organisation_name: string;
  /** ISO 8601, with a time zone. */
  expires_at: string;
};
