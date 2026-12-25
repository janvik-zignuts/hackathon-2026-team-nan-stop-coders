import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';

import { useTeamMutation } from './useTeamMutation';

export const useRenewInvite = () => useTeamMutation(usersService.renewInvite, [userQueries.invites()]);
