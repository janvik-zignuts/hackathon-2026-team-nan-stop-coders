/**
 * Fixed answers to the demo problems, so "Run the model answer" works without running anyone's code in the browser.
 * The real API runs the model answer itself: delete this file when the service is connected.
 */
type Solver = (...args: never[]) => unknown;

const isList = Array.isArray;

export const DEMO_SOLVERS: Record<string, Solver> = {
  'match-each-refund': (payments: number[], refunds: number[]) => {
    const done = new Set(refunds);
    return payments.filter((id) => !done.has(id));
  },

  'busiest-hour': (orders: [number, number][]) => {
    const isHour = (value: unknown) => Number.isInteger(value) && Number(value) >= 0 && Number(value) <= 24;
    if (!orders.every((order) => isList(order) && order.length === 2 && order.every(isHour))) throw new Error();
    const open = new Array<number>(24).fill(0);
    for (const [start, end] of orders) for (let hour = start; hour < end; hour++) open[hour]++;
    return open.indexOf(Math.max(...open));
  },

  'limit-repeat-requests': (requests: [string, number][]) => {
    const recent = new Map<string, number[]>();
    return requests.map(([user, time]) => {
      const live = (recent.get(user) ?? []).filter((earlier) => time - earlier < 60);
      const isAllowed = live.length < 3;
      recent.set(user, isAllowed ? [...live, time] : live);
      return isAllowed;
    });
  },

  'clean-the-phone-list': (phones: string[]) => {
    const digits = phones.map((phone) => phone.replace(/\D/g, ''));
    return [...new Set(digits.filter((phone) => phone.length >= 10).map((phone) => phone.slice(-10)))];
  },

  'next-free-seat': (taken: number[], wanted: number) => {
    const seats = new Set(taken);
    let seat = wanted;
    while (seats.has(seat)) seat++;
    return seat;
  },

  'undo-the-last-change': (changes: string[]) => {
    const kept: string[] = [];
    for (const change of changes) {
      if (change === 'undo') kept.pop();
      else kept.push(change);
    }
    return kept;
  },

  'split-the-bill-fairly': (total: number, people: number) => {
    if (!Number.isInteger(people) || people < 1 || people > 100) throw new Error();
    const share = Math.floor(total / people);
    const extra = total % people;
    return Array.from({ length: people }, (_, index) => (index < extra ? share + 1 : share));
  },

  'stock-across-warehouses': (warehouses: [string, number][][]) => {
    const totals = new Map<string, number>();
    for (const [item, count] of warehouses.flat()) totals.set(item, (totals.get(item) ?? 0) + count);
    return [...totals].sort(([a], [b]) => (a < b ? -1 : 1));
  },

  'order-the-build-steps': (steps: string[], rules: [string, string][]) => {
    const waiting = new Set([...steps].sort());
    const order: string[] = [];
    while (waiting.size) {
      const next = [...waiting].find((step) => !rules.some(([before, after]) => after === step && waiting.has(before)));
      if (next === undefined) return [];
      waiting.delete(next);
      order.push(next);
    }
    return order;
  },

  'cheapest-set-of-coupons': (coupons: [number, number][], target: number) => {
    if (!Number.isInteger(target) || target < 0 || target > 10_000) throw new Error();
    const best = new Array<number>(target + 1).fill(Infinity);
    best[0] = 0;
    for (const [saving, cost] of coupons) {
      for (let goal = target; goal > 0; goal--) {
        best[goal] = Math.min(best[goal], best[Math.max(0, goal - saving)] + cost);
      }
    }
    return Number.isFinite(best[target]) ? best[target] : -1;
  },
};
