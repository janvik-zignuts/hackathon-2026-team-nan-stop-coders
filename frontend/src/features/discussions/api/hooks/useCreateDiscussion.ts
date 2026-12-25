import { useMutation } from '@tanstack/react-query';

import { discussionsService } from '../discussionsService';

export const useCreateDiscussion = () => useMutation({ mutationFn: discussionsService.create });
