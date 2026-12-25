'use client';

import { StageBadges } from '@/components/stageBadges';
import { AsyncContent } from '@/components/asyncContent';
import { LineList } from '@/components/lineList';
import { Panel } from '@/components/panel';
import { TextLink } from '@/components/textLink';
import { Can } from '@/lib/rbac/can';

import { useHomeActions } from '../api/hooks/useHomeActions';

/** People in open campaigns who wait for the signed-in person. Hidden from those who cannot see candidates. */
export function HomeActionsSection() {
  return (
    <Can anyPermission={['candidates.read', 'candidates.review']}>
      <HomeActions />
    </Can>
  );
}

function HomeActions() {
  const actions = useHomeActions();
  return (
    <Panel aria-labelledby="actions-title">
      <h2 id="actions-title">Waiting for you</h2>
      <AsyncContent
        data={actions.data}
        error={actions.error}
        onRetry={() => void actions.refetch()}
        loadingLabel="Loading what waits for you…"
      >
        {({ items, total }) =>
          items.length ? (
            <>
              <LineList>
                {items.map((item) => (
                  <li key={item.application_id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
                    <div className="min-w-0">
                      <TextLink
                        className="py-0 wrap-break-word"
                        href={`/campaigns/${item.campaign_id}/candidates/${item.application_id}`}
                      >
                        {item.name}
                      </TextLink>
                      <p className="wrap-break-word text-muted-foreground">
                        {item.job_title}, {item.campaign_name}
                      </p>
                    </div>
                    <span className="flex flex-wrap items-center gap-2">
                      <strong>{item.next_action.text}</strong>
                      <StageBadges stage={item.stage} onHold={item.on_hold} />
                    </span>
                  </li>
                ))}
              </LineList>
              {total > items.length && (
                <p className="text-muted-foreground">
                  The first {items.length} of {total}. Open a campaign to see the others.
                </p>
              )}
            </>
          ) : (
            <p className="text-muted-foreground">Nothing in your campaigns waits for you.</p>
          )
        }
      </AsyncContent>
    </Panel>
  );
}
