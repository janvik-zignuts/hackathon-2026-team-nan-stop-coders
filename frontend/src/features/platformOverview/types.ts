/** The backend's `PlatformOverview`. Money is in paise. */
export type PlatformOverview = {
  organisations: { invited?: number; active?: number; inactive?: number };
  users: number;
  revenue_this_month_minor: number;
  revenue_total_minor: number;
  currency: string;
  credits_sold: number;
  credits_used: number;
  payments_to_check: number;
  orders_awaiting_payment: number;
  orders_overdue: number;
  organisations_ending_soon: number;
};
