import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';

import { useTeamMutation } from './useTeamMutation';

export const useSetMemberModules = () =>
  useTeamMutation(
    ({ id, disabled }: { id: string; disabled: string[] }) => usersService.setModules(id, disabled),
    [userQueries.lists(), userQueries.roles()],
  );
