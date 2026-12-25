import { useMutation } from '@tanstack/react-query';

import type { MessagePreviewInput } from '../../types';
import { reviewService } from '../reviewService';

/** Saves and sends nothing. */
export const usePreviewMessage = (id: string) =>
  useMutation({ mutationFn: (input: MessagePreviewInput) => reviewService.previewMessage(id, input) });
