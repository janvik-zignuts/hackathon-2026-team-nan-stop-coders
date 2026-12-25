import { useMutation } from '@tanstack/react-query';

import type { CodeLanguage } from '../../types';
import { attemptService } from '../attemptService';

export const useRunCode = (id: string) =>
  useMutation({
    mutationFn: (input: { question_id: string; language: CodeLanguage; code: string }) => attemptService.run(id, input),
    meta: { isCandidate: true },
  });
