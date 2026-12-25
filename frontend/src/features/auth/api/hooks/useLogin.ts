import { useMutation } from '@tanstack/react-query';

import { authService } from '../authService';
import { useStoreSession } from './useStoreSession';

// One hook for each API action: useMutation to write, useQuery to read.
export function useLogin() {
  const storeSession = useStoreSession();
  return useMutation({ mutationFn: authService.login, onSuccess: storeSession });
}
