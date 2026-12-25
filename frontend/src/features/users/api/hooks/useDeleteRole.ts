import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';

import { useTeamMutation } from './useTeamMutation';

export const useDeleteRole = () => useTeamMutation(usersService.deleteRole, [userQueries.roles()]);
