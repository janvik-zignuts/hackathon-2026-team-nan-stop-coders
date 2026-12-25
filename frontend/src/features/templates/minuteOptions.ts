import type { SelectOption } from '@/components/selectBox';

export const toMinuteOptions = (minutes: readonly number[]): SelectOption[] =>
  minutes.map((value) => ({ value: String(value), label: `${value} min` }));
