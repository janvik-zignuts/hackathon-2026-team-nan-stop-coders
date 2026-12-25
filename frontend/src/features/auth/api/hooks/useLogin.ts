import { useMutation } from '@tanstack/react-query';

import { authService } from '../authService';

// One hook for each API action: useMutation to write, useQuery to read.
export const useLogin = () => useMutation({ mutationFn: authService.login });
