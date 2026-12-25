import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';
import type { RoleInput } from '../../schema';
import { useTeamMutation } from './useTeamMutation';

export const useUpdateRole = () =>
  useTeamMutation(
    ({ id, input }: { id: string; input: RoleInput }) => usersService.updateRole(id, input),
    [userQueries.all()],
  );
