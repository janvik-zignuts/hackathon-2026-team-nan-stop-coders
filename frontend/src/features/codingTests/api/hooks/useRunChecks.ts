import { useMutation } from '@tanstack/react-query';

import { codingTestsService } from '../codingTestsService';

export const useRunChecks = () => useMutation({ mutationFn: codingTestsService.runChecks });
