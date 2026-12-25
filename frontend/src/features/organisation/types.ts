export type Credits = { total: number; used: number; /** ISO date */ useBy: string };

export type OrganisationOverview = {
  name: string;
  contactEmail: string;
  plan: string;
  credits: Credits;
};
