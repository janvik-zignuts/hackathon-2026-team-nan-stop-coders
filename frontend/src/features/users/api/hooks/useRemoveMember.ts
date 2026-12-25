import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';

import { useTeamMutation } from './useTeamMutation';

export const useRemoveMember = () => useTeamMutation(usersService.remove, [userQueries.lists(), userQueries.roles()]);
