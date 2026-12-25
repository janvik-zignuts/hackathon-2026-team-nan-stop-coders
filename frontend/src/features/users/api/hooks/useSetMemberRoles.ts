import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';

import { useTeamMutation } from './useTeamMutation';

export const useSetMemberRoles = () =>
  useTeamMutation(
    ({ id, roleIds }: { id: string; roleIds: string[] }) => usersService.setRoles(id, roleIds),
    [userQueries.lists(), userQueries.roles()],
  );
