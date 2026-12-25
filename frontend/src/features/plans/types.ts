import type { AdminPlan } from '@/lib/platform/plans';

/** Body of `POST /platform/plans`. Money is in paise. */
export type PlanCreate = {
  code: string;
  name: string;
  description: string;
  price_minor: number;
  included_credits: number;
  valid_days: number | null;
  is_public: boolean;
  position: number;
};

/** Body of `PATCH /platform/plans/{id}`: only what changes. The code cannot be changed. */
export type PlanUpdate = Partial<Omit<PlanCreate, 'code'> & Pick<AdminPlan, 'is_active'>>;

/** The plan that must stay free, public and active. */
export const FREE_PLAN_CODE = 'free';
