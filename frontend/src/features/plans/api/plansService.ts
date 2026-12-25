import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';
import type { AdminPlan } from '@/lib/platform/plans';

import type { PlanCreate, PlanUpdate } from '../types';

// Listing is shared with the organisation screens: see `lib/platform/plans.ts`.
export const plansService = {
  create: (body: PlanCreate) => api.post<AdminPlan>(urls.PLATFORM.PLANS, body),
  update: (id: string, body: PlanUpdate) => api.patch<AdminPlan>(urls.PLATFORM.PLAN(id), body),
};
