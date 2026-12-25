/** Shapes that several platform (super admin) features share. They follow the backend's schemas. */
export type Paginated<T> = { items: T[]; total: number; page: number; page_size: number };

export type PaymentMethod = 'bank_transfer' | 'upi' | 'cheque' | 'other' | 'razorpay';

/** A transfer the admin saw in the bank account. `amount_minor` is in paise; left out means the order's total. */
export type PaymentCreate = {
  method: PaymentMethod;
  reference: string;
  paid_on: string;
  amount_minor?: number;
  note: string;
};
