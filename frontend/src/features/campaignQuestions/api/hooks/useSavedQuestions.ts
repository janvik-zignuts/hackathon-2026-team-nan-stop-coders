import { useQuery } from '@tanstack/react-query';

import { questionQueries } from '../questionsQueries';
import type { SavedQuestionListParams } from '../questionsService';

export const useSavedQuestions = (params: SavedQuestionListParams) => useQuery(questionQueries.savedList(params));
