'use client';

import { addYears, format, isValid, max as latest, min as earliest, parseISO, startOfDay } from 'date-fns';
import { CalendarDaysIcon } from 'lucide-react';
import {
  useId,
  useRef,
  useState,
  type ChangeEvent,
  type ComponentProps,
  type FocusEvent,
  type KeyboardEvent,
  type MouseEvent,
} from 'react';
import type { DropdownProps } from 'react-day-picker';

import { Button } from '@/components/ui/button';
import { Calendar } from '@/components/ui/calendar';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { cn } from '@/lib/utils';

/** The time a new day starts with, in a field that also asks for a time. */
const DEFAULT_TIME = '09:00';
/** How far the year list reaches from today, where the field itself has no nearer limit. */
const YEARS_AROUND = 10;
/** Without a limit, browsers take a year of up to six digits. */
const LAST_DATES = { date: '9999-12-31', 'datetime-local': '9999-12-31T23:59' };

const toDay = (date: Date) => format(date, 'yyyy-MM-dd');

/** undefined for an empty field, and while a year is still being typed, such as 0202. */
function toDate(value: unknown): Date | undefined {
  if (typeof value !== 'string' || !value) return undefined;
  const date = startOfDay(parseISO(value));
  return isValid(date) && date.getFullYear() >= 1900 ? date : undefined;
}

/** Like typing: the field's own `onChange` runs, whether a form or a parent holds the value. */
function typeInto(input: HTMLInputElement, value: string) {
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set?.call(input, value);
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

/** The month and the year above the days, in the app's own dropdown. */
function MonthOrYear({ options = [], value, onChange, 'aria-label': label }: DropdownProps) {
  return (
    <Select
      items={options}
      // Without this the first press beside the list is caught by a layer over the page, and closes the calendar.
      modal={false}
      value={Number(value)}
      onValueChange={(next) => {
        // The calendar expects the event of a native select, and reads only its value.
        if (next !== null) onChange?.({ target: { value: String(next) } } as ChangeEvent<HTMLSelectElement>);
      }}
    >
      {/* `relative` lifts it above the row of the two arrows. */}
      <SelectTrigger size="sm" aria-label={label} className="relative border-transparent font-bold hover:bg-muted">
        <SelectValue />
      </SelectTrigger>
      <SelectContent className="max-h-[min(16rem,var(--available-height))] min-w-24 [scrollbar-width:thin]">
        {options.map((option) => (
          <SelectItem key={option.value} value={option.value} disabled={option.disabled}>
            {option.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

// Kept outside the component: a new object each time would build the dropdowns again.
const CALENDAR_PARTS = { Dropdown: MonthOrYear };

type DatePanelProps = {
  /** As the field holds it: "2026-12-26", "2026-12-26T09:00" or empty. */
  value: string;
  onValueChange: (value: string) => void;
  onClose: () => void;
  hasTime: boolean;
  isClearable: boolean;
  firstDay: Date | undefined;
  lastDay: Date | undefined;
};

/** The days, the time when the field has one, and the shortcuts. */
function DatePanel({ value, onValueChange, onClose, hasTime, isClearable, firstDay, lastDay }: DatePanelProps) {
  const timeId = useId();
  const selected = toDate(value);
  const [, time = DEFAULT_TIME] = value.split('T');

  const today = startOfDay(new Date());
  const isTodayAllowed = (!firstDay || today >= firstDay) && (!lastDay || today <= lastDay);
  const nearestDay = firstDay && today < firstDay ? firstDay : lastDay && today > lastDay ? lastDay : today;
  // A chosen day outside the limits would open a month without any day to choose.
  const isInLimits = selected && (!firstDay || selected >= firstDay) && (!lastDay || selected <= lastDay);
  const [month, setMonth] = useState(isInLimits ? selected : nearestDay);

  // The list of years holds the chosen one too, however far away it is.
  const firstYear = latest([addYears(today, -YEARS_AROUND), firstDay ?? 0]);
  const lastYear = earliest([addYears(today, YEARS_AROUND), lastDay ?? addYears(today, YEARS_AROUND)]);
  const reach = selected ?? nearestDay;

  const pick = (day: Date) => {
    onValueChange(hasTime ? `${toDay(day)}T${time}` : toDay(day));
    setMonth(day);
    // With a time there is one more thing to choose.
    if (!hasTime) onClose();
  };

  return (
    <>
      <Calendar
        mode="single"
        required
        captionLayout="dropdown"
        selected={selected}
        onSelect={pick}
        month={month}
        onMonthChange={setMonth}
        startMonth={earliest([reach, firstYear])}
        endMonth={latest([reach, lastYear])}
        disabled={[...(firstDay ? [{ before: firstDay }] : []), ...(lastDay ? [{ after: lastDay }] : [])]}
        components={CALENDAR_PARTS}
      />
      {hasTime && (
        <div className="mt-3 flex items-center justify-between gap-3 border-t pt-3">
          <Label htmlFor={timeId}>Time</Label>
          <Input
            id={timeId}
            type="time"
            value={time}
            disabled={!selected}
            onChange={({ target }) => {
              if (selected && target.value) onValueChange(`${toDay(selected)}T${target.value}`);
            }}
            className="w-36 [&::-webkit-calendar-picker-indicator]:hidden"
          />
        </div>
      )}
      <div className="mt-2 flex items-center justify-between gap-2 border-t pt-2">
        <Button type="button" variant="ghost" disabled={!isTodayAllowed} onClick={() => pick(today)}>
          Today
        </Button>
        {hasTime && (
          <Button type="button" disabled={!selected} onClick={onClose}>
            Done
          </Button>
        )}
        {!hasTime && isClearable && value && (
          <Button
            type="button"
            variant="ghost"
            onClick={() => {
              onValueChange('');
              onClose();
            }}
          >
            Clear
          </Button>
        )}
      </div>
    </>
  );
}

type DateInputProps = Omit<ComponentProps<typeof Input>, 'type'> & {
  type: 'date' | 'datetime-local';
  /** Names the calendar for screen readers. */
  label: string;
};

/**
 * A date field that can be typed in, with the app's calendar in place of the browser's. `TextInput` uses it for
 * `type="date"` and `type="datetime-local"`, so there is no need to use it directly.
 */
export function DateInput({ type, label, className, onBlur, onClick, onKeyDown, ...inputProps }: DateInputProps) {
  const { min, max, required, disabled, readOnly } = inputProps;
  const fieldRef = useRef<HTMLDivElement>(null);
  const popupRef = useRef<HTMLDivElement>(null);
  const [isOpen, setIsOpen] = useState(false);
  // What the field holds while the calendar is open. A form keeps its value in the input itself.
  const [value, setValue] = useState('');
  const canPick = !disabled && !readOnly;

  const getInput = () => fieldRef.current?.querySelector('input');

  const changeOpen = (next: boolean) => {
    if (next) setValue(getInput()?.value ?? '');
    setIsOpen(next);
  };

  // The lists of months and years open outside the calendar's own box. Using one must not close the calendar.
  const isUsingList = ({ target }: Event) =>
    (target instanceof Element && !!target.closest('[data-slot="select-content"]')) ||
    !!popupRef.current?.querySelector('[data-slot="select-trigger"][data-popup-open]');

  // The browser's own calendar must not open beside this one. On a touch screen a tap still opens the phone's.
  const handleClick = (event: MouseEvent<HTMLInputElement>) => {
    onClick?.(event);
    if (window.matchMedia('(pointer: fine)').matches) event.preventDefault();
  };
  const handleKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    onKeyDown?.(event);
    const opensPicker = event.key === ' ' || event.key === 'F4' || (event.altKey && event.key === 'ArrowDown');
    if (!opensPicker || !canPick) return;
    event.preventDefault();
    changeOpen(true);
  };
  // Going to the calendar is not leaving the field, so it must not validate it.
  const handleBlur = (event: FocusEvent<HTMLInputElement>) => {
    const next = event.relatedTarget;
    if (fieldRef.current?.contains(next) || popupRef.current?.contains(next)) return;
    onBlur?.(event);
  };

  return (
    <div ref={fieldRef}>
      <Input
        {...inputProps}
        type={type}
        max={max || LAST_DATES[type]}
        onClick={handleClick}
        onKeyDown={handleKeyDown}
        onBlur={handleBlur}
        className={cn('pr-12 [&::-webkit-calendar-picker-indicator]:hidden', className)}
      />
      <Popover
        open={isOpen}
        onOpenChange={(next, details) => {
          if (!next && isUsingList(details.event)) details.cancel();
          else changeOpen(next);
        }}
      >
        <PopoverTrigger
          disabled={!canPick}
          render={
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label={`Open the calendar: ${label}`}
              className="absolute inset-y-0 right-0.5 my-auto"
            />
          }
        >
          <CalendarDaysIcon aria-hidden />
        </PopoverTrigger>
        <PopoverContent
          ref={popupRef}
          anchor={fieldRef}
          aria-label={`Calendar: ${label}`}
          // The chosen day, or today, so that the arrow keys work at once.
          initialFocus={() => popupRef.current?.querySelector<HTMLElement>('button[data-day][tabindex="0"]') ?? true}
        >
          <DatePanel
            value={value}
            onValueChange={(next) => {
              const input = getInput();
              if (input) typeInto(input, next);
              setValue(next);
            }}
            onClose={() => setIsOpen(false)}
            hasTime={type === 'datetime-local'}
            isClearable={!required}
            firstDay={toDate(min)}
            lastDay={toDate(max)}
          />
        </PopoverContent>
      </Popover>
    </div>
  );
}
