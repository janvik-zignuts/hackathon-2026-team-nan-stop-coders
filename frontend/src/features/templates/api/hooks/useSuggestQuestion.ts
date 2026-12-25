import { useMutation } from '@tanstack/react-query';

import { templatesService } from '../templatesService';

export const useSuggestQuestion = () => useMutation({ mutationFn: templatesService.suggestQuestion });
