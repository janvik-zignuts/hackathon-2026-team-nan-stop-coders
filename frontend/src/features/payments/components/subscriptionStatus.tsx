import { Badge } from '@/components/ui/badge';

import { SUBSCRIPTION_STATUS_DISPLAY } from '../display';
import type { OrderStatus } from '../types';

export function SubscriptionStatus({ status }: { status: OrderStatus }) {
  const display = SUBSCRIPTION_STATUS_DISPLAY[status];
  if (!display) return <span className="font-normal text-muted-foreground">Not paid yet</span>;
  return <Badge variant={display.variant}>{display.label}</Badge>;
}
