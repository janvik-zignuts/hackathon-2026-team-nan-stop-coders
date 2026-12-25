'use client';

import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { PageControls } from '@/components/pageControls';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { formatDateTime } from '@/lib/formatDate';
import { useLocalPagination } from '@/lib/hooks/useLocalPagination';

import { useHistory } from '../../api/hooks/useHistory';

/** The server's names for "nobody from the team". */
const ACTORS: Record<string, string> = { system: 'Automatic', candidate: 'The candidate' };

/** Everything that happened with this application. Loaded only when someone asks for it. */
export function HistoryPanel({ applicationId }: { applicationId: string }) {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <Panel aria-labelledby="history-title">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="history-title">Full history</h2>
        <Button type="button" variant="outline" aria-expanded={isOpen} onClick={() => setIsOpen(!isOpen)}>
          {isOpen ? 'Hide history' : 'Show history'}
        </Button>
      </div>
      {isOpen && <History applicationId={applicationId} />}
    </Panel>
  );
}

function History({ applicationId }: { applicationId: string }) {
  const { page, pageSize, setPage, setPageSize } = useLocalPagination(20);
  const history = useHistory(applicationId, { page, page_size: pageSize });
  return (
    <AsyncContent
      data={history.data}
      error={history.error}
      onRetry={() => void history.refetch()}
      loadingLabel="Loading the history…"
    >
      {({ items, total }) =>
        items.length ? (
          <>
            <ul className="divide-y">
              {items.map((item) => (
                <li key={item.id} className="flex flex-wrap justify-between gap-x-4 py-2">
                  <span className="wrap-break-word">{item.label}</span>
                  <span className="text-muted-foreground">
                    {ACTORS[item.actor] ?? item.actor}, {formatDateTime(item.created_at)}
                  </span>
                </li>
              ))}
            </ul>
            <PageControls
              page={page}
              pageSize={pageSize}
              total={total}
              onPageChange={setPage}
              onPageSizeChange={setPageSize}
            />
          </>
        ) : (
          <p className="text-muted-foreground">Nothing yet.</p>
        )
      }
    </AsyncContent>
  );
}
