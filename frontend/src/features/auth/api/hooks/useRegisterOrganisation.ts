import { useMutation } from '@tanstack/react-query';

import { authService } from '../authService';

export const useRegisterOrganisation = () => useMutation({ mutationFn: authService.registerOrganisation });
