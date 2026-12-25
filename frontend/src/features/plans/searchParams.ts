import { parseAsStringLiteral } from 'nuqs/server';

export const PLAN_VIEWS = ['active', 'retired'] as const;

export const planSearchParams = {
  show: parseAsStringLiteral(PLAN_VIEWS).withDefault('active').withOptions({ history: 'push' }),
};
