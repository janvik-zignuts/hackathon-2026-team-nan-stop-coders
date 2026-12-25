import { LoaderCircleIcon } from 'lucide-react';

import { ResultView } from './resultView';

/**
 * From the end of the payment window until the order says how it ended. The payment page and the page after it
 * both show this, so that the wait looks like one screen.
 */
export function ConfirmingPaymentView() {
  return (
    <ResultView
      tone="waiting"
      icon={<LoaderCircleIcon className="animate-spin motion-reduce:animate-none" />}
      title="Confirming your payment…"
      description="This can take up to a minute. Please keep this page open and do not pay again."
    />
  );
}
