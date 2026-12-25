import type { OnlinePayment, OnlinePaymentResult } from './types';

const SCRIPT_URL = 'https://checkout.razorpay.com/v1/checkout.js';

type RazorpayOptions = {
  key: string;
  order_id: string;
  amount: number;
  currency: string;
  name: string;
  description: string;
  handler: (result: OnlinePaymentResult) => void;
  modal: { ondismiss: () => void };
};

declare global {
  interface Window {
    Razorpay?: new (options: RazorpayOptions) => { open: () => void };
  }
}

let loading: Promise<void> | undefined;

/** Razorpay's own script, which must come from its address. Loaded once, and only when someone pays. */
function loadScript(): Promise<void> {
  loading ??= new Promise<void>((resolve, reject) => {
    const script = document.createElement('script');
    script.src = SCRIPT_URL;
    script.onload = () => resolve();
    script.onerror = () => {
      script.remove();
      loading = undefined; // so that the next try loads it again
      reject(new Error('The Razorpay script did not load.'));
    };
    document.head.append(script);
  });
  return loading;
}

/**
 * Opens the payment window. Answers null when it was closed without paying: a payment that failed can be
 * repeated inside the window, so closing it is the only end without a result.
 */
export async function openRazorpay(payment: OnlinePayment): Promise<OnlinePaymentResult | null> {
  await loadScript();
  const { Razorpay } = window;
  if (!Razorpay) throw new Error('Razorpay is not available.');
  return new Promise((resolve) => {
    new Razorpay({
      key: payment.key_id,
      order_id: payment.razorpay_order_id,
      amount: payment.amount_minor,
      currency: payment.currency,
      name: payment.name,
      description: payment.description,
      // Only what the API accepts: the window adds the order's ID.
      handler: ({ razorpay_payment_id, razorpay_signature }) => resolve({ razorpay_payment_id, razorpay_signature }),
      modal: { ondismiss: () => resolve(null) },
    }).open();
  });
}
