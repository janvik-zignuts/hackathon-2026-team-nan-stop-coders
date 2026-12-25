import { Badge } from '@/components/ui/badge';

import { PAYMENT_STATUS_DISPLAY } from '../display';
import type { PaymentStatus } from '../types';

export function TransactionStatusBadge({ status }: { status: PaymentStatus }) {
  const { label, variant } = PAYMENT_STATUS_DISPLAY[status];
  return <Badge variant={variant}>{label}</Badge>;
}
