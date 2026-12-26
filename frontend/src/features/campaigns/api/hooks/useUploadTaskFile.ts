import { useMutation } from '@tanstack/react-query';

import { campaignsService } from '../campaignsService';

/** Keeps a file for the candidates. It belongs to the task once the task is saved with it. */
export const useUploadTaskFile = () => useMutation({ mutationFn: campaignsService.uploadTaskFile });
