import { useMutation } from '@tanstack/react-query';

import { usersService } from '../usersService';

// No list to refresh: an invited person is not a member until they accept.
export const useInviteMember = () => useMutation({ mutationFn: usersService.invite });
