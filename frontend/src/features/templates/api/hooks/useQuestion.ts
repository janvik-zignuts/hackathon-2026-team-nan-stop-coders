import { useQuery } from '@tanstack/react-query';

import { templateQueries } from '../templatesQueries';

export const useQuestion = (id: string) => useQuery(templateQueries.question(id));
