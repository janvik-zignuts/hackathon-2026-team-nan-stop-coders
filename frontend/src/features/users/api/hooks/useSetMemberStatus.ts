import { userQueries } from '../usersQueries';
import { usersService } from '../usersService';
import type { Member } from '../../types';
import { useTeamMutation } from './useTeamMutation';

export const useSetMemberStatus = () =>
  useTeamMutation(
    ({ id, status }: { id: string; status: Member['status'] }) => usersService.setStatus(id, status),
    [userQueries.lists(), userQueries.roles()],
  );
