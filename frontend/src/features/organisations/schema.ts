import * as z from 'zod';

import { organisationAndAdminShape } from '@/lib/forms/organisationFields';

export const inviteOrganisationSchema = z.object({ ...organisationAndAdminShape, modules: z.array(z.string()) });

export type InviteOrganisationInput = z.infer<typeof inviteOrganisationSchema>;
