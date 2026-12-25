import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';

import { useTeamMutation } from './useTeamMutation';

export const useCreateRole = () => useTeamMutation(usersService.createRole, [userQueries.roles()]);
