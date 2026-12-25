import {
  AlarmClockIcon,
  BanknoteIcon,
  CoinsIcon,
  HourglassIcon,
  IndianRupeeIcon,
  MicIcon,
  ReceiptTextIcon,
  UsersIcon,
} from 'lucide-react';
import Link from 'next/link';
import type { ReactNode } from 'react';

import { KeyValueList } from '@/components/keyValueList';
import { Panel, type PanelTone } from '@/components/panel';
import { StatPanel } from '@/components/statPanel';
import { TextLink } from '@/components/textLink';
import { Button } from '@/components/ui/button';
import { formatMoney } from '@/lib/platform/money';
import { isHiddenPage } from '@/lib/rbac/hiddenPages';
import { cn } from '@/lib/utils';

import type { PlatformOverview } from '../types';

const count = new Intl.NumberFormat('en-IN');

type Task = {
  title: string;
  value: number;
  /** Used when the value is above 0. */
  tone: PanelTone;
  description: string;
  /** Shown when the value is 0. */
  done: string;
  href: string;
  action: string;
  icon: ReactNode;
};

const getTasks = (overview: PlatformOverview): Task[] => [
  {
    title: 'Payments to check',
    value: overview.payments_to_check,
    tone: 'sun',
    description: 'Customers who say they have paid.',
    done: 'No reported payments are waiting.',
    href: '/admin/payments?tab=orders&payment_reported=true',
    action: 'Check payments',
    icon: <ReceiptTextIcon />,
  },
  {
    title: 'Overdue orders',
    value: overview.orders_overdue,
    tone: 'coral',
    description: 'Pay later orders past their due date.',
    done: 'No order is overdue.',
    href: '/admin/payments?tab=orders&status=overdue',
    action: 'View orders',
    icon: <AlarmClockIcon />,
  },
  {
    title: 'Credits ending soon',
    value: overview.organisations_ending_soon,
    tone: 'sun',
    description: 'Organisations with unused credits that end within 7 days.',
    done: 'No credits end in the next 7 days.',
    href: '/admin/organisations?status=active',
    action: 'View active organisations',
    icon: <HourglassIcon />,
  },
  {
    title: 'Awaiting payment',
    value: overview.orders_awaiting_payment,
    tone: 'mint',
    description: 'Open orders that are not overdue.',
    done: 'No order is waiting for money.',
    href: '/admin/payments?tab=orders&status=awaiting_payment',
    action: 'View orders',
    icon: <BanknoteIcon />,
  },
];

const ORGANISATION_STATUSES = [
  { status: 'active', label: 'Active' },
  { status: 'invited', label: 'Invited' },
  { status: 'inactive', label: 'Deactivated' },
] as const;

// Long amounts wrap instead of leaving the card on a narrow screen.
const WRAP = '[&_p]:wrap-anywhere';
// Numbers start at the same height across a row. By default a StatPanel keeps them at its foot.
const FROM_TOP = 'justify-start';

export function OverviewView({ overview }: { overview: PlatformOverview }) {
  const { organisations, currency } = overview;
  const organisationTotal = ORGANISATION_STATUSES.reduce((sum, { status }) => sum + (organisations[status] ?? 0), 0);

  return (
    <div className="@container flex flex-col gap-8">
      <section aria-labelledby="overview-tasks" className="flex flex-col gap-4">
        <h2 id="overview-tasks">To follow up</h2>
        <div className="grid gap-4 @xl:grid-cols-2 @5xl:grid-cols-4">
          {getTasks(overview).map(({ title, value, tone, description, done, href, action, icon }) => (
            <StatPanel
              key={title}
              title={title}
              icon={icon}
              tone={value > 0 ? tone : 'default'}
              value={count.format(value)}
              className={cn(WRAP, FROM_TOP, '[&>div:last-child]:flex-1')}
            >
              <p>{value > 0 ? description : done}</p>
              {/* Pushed to the foot of the card, so the buttons of a row line up whatever the text above. */}
              <div className="mt-auto flex pt-3">
                <Button
                  variant="outline"
                  className="w-full text-foreground max-sm:whitespace-normal"
                  nativeButton={false}
                  render={<Link href={href} />}
                >
                  {action}
                </Button>
              </div>
            </StatPanel>
          ))}
        </div>
      </section>

      <section aria-labelledby="overview-money" className="flex flex-col gap-4">
        <h2 id="overview-money">Revenue and credits</h2>
        <div className="grid gap-4 @xl:grid-cols-2 @5xl:grid-cols-4">
          <StatPanel
            title="Revenue this month"
            icon={<IndianRupeeIcon />}
            value={formatMoney(overview.revenue_this_month_minor, currency)}
            description="Money received, minus refunds."
            className={cn(WRAP, FROM_TOP)}
          />
          <StatPanel
            title="Total revenue"
            icon={<IndianRupeeIcon />}
            value={formatMoney(overview.revenue_total_minor, currency)}
            description="Money received, minus refunds."
            className={cn(WRAP, FROM_TOP)}
          />
          <StatPanel
            title="Credits sold"
            icon={<CoinsIcon />}
            value={count.format(overview.credits_sold)}
            description="From all paid orders."
            className={cn(WRAP, FROM_TOP)}
          />
          <StatPanel
            title="Credits used"
            icon={<MicIcon />}
            value={count.format(overview.credits_used)}
            description="Interviews that were started."
            className={cn(WRAP, FROM_TOP)}
          />
        </div>
      </section>

      <div className="grid gap-4 @3xl:grid-cols-2">
        <Panel aria-labelledby="overview-organisations">
          <h2 id="overview-organisations">Organisations</h2>
          <KeyValueList
            items={[
              ...ORGANISATION_STATUSES.map(({ status, label }) => ({
                label,
                value: (
                  <TextLink href={`/admin/organisations?status=${status}`} className="min-w-11 py-1">
                    {count.format(organisations[status] ?? 0)}
                    <span className="sr-only"> {label.toLowerCase()} organisations</span>
                  </TextLink>
                ),
              })),
              { label: 'Total', value: count.format(organisationTotal) },
            ]}
          />
          <TextLink href="/admin/organisations" className="self-start">
            All organisations
          </TextLink>
        </Panel>
        <StatPanel
          title="Active users"
          icon={<UsersIcon />}
          tone="mint"
          value={count.format(overview.users)}
          description="Active accounts, without platform admins."
          className={WRAP}
        >
          {!isHiddenPage('/admin/users') && (
            <TextLink href="/admin/users" className="self-start">
              Manage users
            </TextLink>
          )}
        </StatPanel>
      </div>
    </div>
  );
}
