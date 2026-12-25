import { KeyValueList } from '@/components/keyValueList';
import { ModalFooter } from '@/components/modal';
import { Note } from '@/components/note';
import { Button } from '@/components/ui/button';
import { formatMoney } from '@/lib/platform/money';

import type { PlanGiven } from '../types';

const ORDER_STATUS = {
  awaiting_payment: 'Waiting for payment',
  paid: 'Paid',
  cancelled: 'Cancelled',
  refunded: 'Refunded',
  overdue: 'Overdue',
} as const;

const describeEmail = (sent: boolean | null) => {
  if (sent === null) return 'The owner already has a login, so no set-password link was sent.';
  if (sent) return 'The owner was emailed a new link to set a password.';
  return 'The email with the set-password link could not be sent. Renew the invite to get a link.';
};

/** The content of a `Modal` that reports a plan that was just given. */
export function PlanGivenView({ given, onDone }: { given: PlanGiven; onDone: () => void }) {
  const { order, email_sent, organisation } = given;
  return (
    <div className="flex flex-col gap-4">
      <KeyValueList
        items={[
          ...(order
            ? [
                { label: 'Plan', value: order.plan_name },
                { label: 'Order', value: order.reference },
                { label: 'Total with GST', value: formatMoney(order.total_minor, order.currency) },
                { label: 'Credits in the order', value: order.credits },
                { label: 'Order status', value: ORDER_STATUS[order.status] },
              ]
            : [{ label: 'Plan', value: 'Free' }]),
          { label: 'Credits usable now', value: organisation.credits_left },
        ]}
      />
      <Note>{describeEmail(email_sent)}</Note>
      <ModalFooter>
        <Button type="button" onClick={onDone}>
          Done
        </Button>
      </ModalFooter>
    </div>
  );
}
