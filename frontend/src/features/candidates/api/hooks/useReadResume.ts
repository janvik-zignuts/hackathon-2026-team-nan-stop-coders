import { useMutation } from '@tanstack/react-query';

import { candidatesService } from '../candidatesService';

export const useReadResume = () => useMutation({ mutationFn: candidatesService.readResume });
