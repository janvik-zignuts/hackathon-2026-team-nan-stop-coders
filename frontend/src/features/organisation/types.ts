/** The part of the API's answer that the page shows. */
export type OrganisationOverview = {
  id: string;
  name: string;
  /** Company contact email. */
  email: string | null;
  /** null when there are no running credits. */
  plan: { name: string } | null;
};
