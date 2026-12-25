import { KeyValueList } from '@/components/keyValueList';
import { formatMoney } from '@/lib/platform/money';
import type { PublicPlan } from '@/lib/platform/publicPlans';
import { cn } from '@/lib/utils';

import { formatValidity } from '../../display';

const TONES = ['bg-secondary', 'bg-sun-soft', 'bg-coral-soft'] as const;

type PlanOptionProps = {
  plan: PublicPlan;
  /** Its place in the list, which sets the colour. */
  index: number;
  isSelected: boolean;
  onSelect: () => void;
};

/** A plan as one large radio button. */
export function PlanOption({ plan, index, isSelected, onSelect }: PlanOptionProps) {
  const { code, name, description, price_minor, currency, included_credits, valid_days } = plan;
  return (
    <label
      data-tinted=""
      className={cn(
        'group/panel flex min-w-0 cursor-pointer flex-col gap-4 rounded-xl border-2 border-transparent p-5 transition-colors has-checked:border-primary has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ring',
        TONES[index % TONES.length],
      )}
    >
      <span className="flex items-center justify-between gap-3">
        <span className="min-w-0 text-xl font-extrabold wrap-break-word">{name}</span>
        <input
          type="radio"
          name="plan"
          value={code}
          checked={isSelected}
          onChange={onSelect}
          className="size-6 shrink-0 accent-primary"
        />
      </span>
      <span className="text-4xl font-extrabold tabular-nums">{formatMoney(price_minor, currency)}</span>
      {description && <span>{description}</span>}
      <KeyValueList
        items={[
          { label: 'Credits', value: included_credits.toLocaleString('en-IN') },
          { label: 'Price per interview', value: formatMoney(Math.round(price_minor / included_credits), currency) },
          { label: 'Valid for', value: formatValidity(valid_days) },
        ]}
      />
    </label>
  );
}
