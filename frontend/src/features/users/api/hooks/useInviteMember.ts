import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';

import { useTeamMutation } from './useTeamMutation';

export const useInviteMember = () => useTeamMutation(usersService.invite, [userQueries.invites()]);
