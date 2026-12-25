import { format } from 'date-fns';
import { ArrowRightIcon, CoinsIcon, PackageIcon, SendIcon, UsersIcon, XIcon } from 'lucide-react';
import Link from 'next/link';

import { KeyValueList } from '@/components/keyValueList';
import { LineList } from '@/components/lineList';
import { Panel } from '@/components/panel';
import { StatPanel } from '@/components/statPanel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDay } from '@/lib/formatDate';
import { formatMoney } from '@/lib/platform/money';
import { isHiddenPage } from '@/lib/rbac/hiddenPages';

import { STATUS_DISPLAY } from '../status';
import { ORGANISATION_STATUSES, type OrganisationDetail, type StatusEvent } from '../types';

const missing = <span className="font-normal text-muted-foreground">Not set</span>;

export function OrganisationStats({ organisation }: { organisation: OrganisationDetail }) {
  const { credits_left, plan, members } = organisation;
  return (
    <div className="grid gap-4 sm:grid-cols-3">
      <StatPanel
        tone="mint"
        icon={<CoinsIcon />}
        title="Credits left"
        value={credits_left}
        description="Can be used now"
      />
      <StatPanel
        tone="sun"
        icon={<PackageIcon />}
        title="Plan"
        value={<span className="wrap-anywhere">{plan?.name ?? 'None'}</span>}
        description={
          plan
            ? `${plan.included_credits} credits, ${formatMoney(plan.price_minor, plan.currency)} before GST`
            : 'No running credits'
        }
      />
      {/* The API sends at most 100 members. */}
      <StatPanel
        icon={<UsersIcon />}
        title="Members"
        value={members.length >= 100 ? '100+' : members.length}
        description="People in this organisation"
      />
    </div>
  );
}

export function CompanyPanel({ organisation }: { organisation: OrganisationDetail }) {
  const { industry, website, phone, email, join_method, created_at } = organisation;
  return (
    <Panel aria-labelledby="company-title">
      <h2 id="company-title">Company</h2>
      <KeyValueList
        items={[
          { label: 'Industry', value: industry || missing },
          {
            label: 'Website',
            // Only web addresses become links, whatever the value holds.
            value:
              website && /^https?:\/\//i.test(website) ? (
                <a href={website} target="_blank" rel="noreferrer" className="text-primary underline">
                  {website}
                </a>
              ) : (
                website || missing
              ),
          },
          { label: 'Phone', value: phone ?? missing },
          { label: 'Email', value: email ?? missing },
          { label: 'Joined by', value: join_method === 'request' ? 'Registration' : 'Invite' },
          { label: 'Created', value: formatDay(created_at) },
        ]}
      />
    </Panel>
  );
}

export function OwnerPanel({
  organisation,
  onRenewInvite,
  onCancelInvite,
}: {
  organisation: OrganisationDetail;
  onRenewInvite: () => void;
  onCancelInvite: () => void;
}) {
  const { owner, status, invited_name, invited_email, invited_phone } = organisation;
  const isInvited = status === 'invited';
  const person = owner ?? { name: invited_name, email: invited_email, phone: invited_phone };
  return (
    <Panel aria-labelledby="owner-title">
      <h2 id="owner-title">{owner ? 'Owner' : 'Invited person'}</h2>
      {person.name || person.email ? (
        <KeyValueList
          items={[
            { label: 'Name', value: person.name ?? missing },
            { label: 'Email', value: person.email ?? missing },
            { label: 'Phone', value: person.phone ?? missing },
          ]}
        />
      ) : (
        <p className="text-muted-foreground">There is no owner and no open invite.</p>
      )}
      {isInvited && (
        <div className="flex flex-wrap gap-3">
          <Button type="button" variant="outline" onClick={onRenewInvite}>
            <SendIcon aria-hidden />
            Renew invite
          </Button>
          <Button type="button" variant="outline-destructive" onClick={onCancelInvite}>
            <XIcon aria-hidden />
            Cancel invite
          </Button>
        </div>
      )}
    </Panel>
  );
}

const RELATED = [
  { path: '/admin/subscriptions', label: 'Subscriptions' },
  { path: '/admin/invoices', label: 'Invoices' },
  { path: '/admin/transactions', label: 'Transaction history' },
  { path: '/admin/users', label: 'Users' },
  { path: '/admin/activity', label: 'Activity' },
] as const;

export function RelatedLinks({ organisationId }: { organisationId: string }) {
  return (
    <Panel aria-labelledby="related-title">
      <h2 id="related-title">Records of this organisation</h2>
      <nav aria-labelledby="related-title" className="flex flex-wrap gap-3">
        {RELATED.filter(({ path }) => !isHiddenPage(path)).map(({ path, label }) => (
          <Button
            key={path}
            variant="outline"
            nativeButton={false}
            render={<Link href={`${path}?${new URLSearchParams({ organisation_id: organisationId })}`} />}
          >
            {label}
            <ArrowRightIcon aria-hidden />
          </Button>
        ))}
      </nav>
    </Panel>
  );
}

const statusLabel = (value: string) => {
  const known = ORGANISATION_STATUSES.find((status) => status === value);
  return known ? STATUS_DISPLAY[known].label : value;
};

export function StatusHistory({ events }: { events: readonly StatusEvent[] }) {
  return (
    <Panel aria-labelledby="history-title">
      <h2 id="history-title">Status history</h2>
      {events.length ? (
        <LineList as="ol">
          {events.map((event) => (
            <li key={`${event.created_at}-${event.to_status}`} className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                {event.from_status && (
                  <>
                    <Badge variant="secondary">{statusLabel(event.from_status)}</Badge>
                    <span>to</span>
                  </>
                )}
                <Badge variant="outline">{statusLabel(event.to_status)}</Badge>
              </div>
              {event.reason && <p className="wrap-break-word">{event.reason}</p>}
              <p className="text-sm text-muted-foreground">
                {format(new Date(event.created_at), 'd MMM yyyy, HH:mm')}
                {event.actor_name ? ` by ${event.actor_name}` : ''}
              </p>
            </li>
          ))}
        </LineList>
      ) : (
        <p className="text-muted-foreground">No changes recorded.</p>
      )}
    </Panel>
  );
}
