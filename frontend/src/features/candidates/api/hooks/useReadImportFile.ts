import { useMutation } from '@tanstack/react-query';

import { candidatesService } from '../candidatesService';

export const useReadImportFile = () => useMutation({ mutationFn: candidatesService.readImportFile });
