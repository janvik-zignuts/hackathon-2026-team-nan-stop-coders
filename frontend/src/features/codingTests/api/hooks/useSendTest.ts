import { useMutation } from '@tanstack/react-query';

import { codingTestsService } from '../codingTestsService';

export const useSendTest = () => useMutation({ mutationFn: codingTestsService.sendTest });
