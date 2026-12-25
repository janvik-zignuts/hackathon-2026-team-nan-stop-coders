import { useMutation } from '@tanstack/react-query';

import { authService } from '../authService';

export function useChangePassword() {
  return useMutation({ mutationFn: authService.changePassword });
}
