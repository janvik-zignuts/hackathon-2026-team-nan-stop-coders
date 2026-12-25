import { useMutation } from '@tanstack/react-query';

import { candidatesService } from '../candidatesService';

/** Uploads one of several resumes. `useReadings` then says when they are read. */
export const useUploadResume = () => useMutation({ mutationFn: (file: File) => candidatesService.uploadResume(file) });
