/** "₹1,180" or "₹1,180.50". The API sends money as whole paise. */
export const formatMoney = (minor: number, currency = 'INR') =>
  new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency,
    minimumFractionDigits: minor % 100 === 0 ? 0 : 2,
  }).format(minor / 100);

/** A typed amount such as "1180.50" in paise. */
export const toMinor = (amount: string) => Math.round(Number(amount) * 100);
