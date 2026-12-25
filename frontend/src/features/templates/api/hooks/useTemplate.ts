import { useQuery } from '@tanstack/react-query';

import { templateQueries } from '../templatesQueries';

export const useTemplate = () => useQuery(templateQueries.current());
