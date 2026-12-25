import { useMutation } from '@tanstack/react-query';

import { authService } from '../authService';

export function useForgotPassword() {
  return useMutation({ mutationFn: authService.forgotPassword });
}
