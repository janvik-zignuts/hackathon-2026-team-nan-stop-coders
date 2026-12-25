import { useQuery } from '@tanstack/react-query';

import { templateQueries } from '../templatesQueries';

export const useStarterTemplates = () => useQuery(templateQueries.starters());
