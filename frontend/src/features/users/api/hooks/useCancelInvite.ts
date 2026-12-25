import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';

import { useTeamMutation } from './useTeamMutation';

export const useCancelInvite = () => useTeamMutation(usersService.cancelInvite, [userQueries.invites()]);
