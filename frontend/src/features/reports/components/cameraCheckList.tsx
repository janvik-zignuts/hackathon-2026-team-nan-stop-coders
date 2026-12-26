import Link from 'next/link';

import { LineList } from '@/components/lineList';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { cameraEventLabel, whyNotChecked } from '@/lib/cameraChecks';
import { formatDateTime } from '@/lib/formatDate';

import { getProfileHref } from '../display';
import type { Report, ReportCameraChecks } from '../types';

type CameraCheckListProps = { report: Pick<Report, 'id' | 'campaign_id' | 'type'>; checks: ReportCameraChecks[] };

/** The camera checks of each interview in short. The pictures and the review are on the profile. */
export function CameraCheckList({ report, checks }: CameraCheckListProps) {
  return (
    <LineList>
      {checks.map(({ session_id, status, counts, unreviewed_count: open, started_at }) => {
        const reason = whyNotChecked(status);
        const query = new URLSearchParams({ interview: session_id, results: 'camera' });
        return (
          <li key={session_id} className="flex min-w-0 flex-col gap-3">
            <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
              <div className="min-w-0 flex-[1_1_15rem] wrap-break-word">
                <strong className="tabular-nums">Camera checks{started_at && `, ${formatDateTime(started_at)}`}</strong>
                {reason && <p>{reason}</p>}
                {!reason && counts.length === 0 && (
                  <p>{status === 'finished' ? 'Nothing was noticed.' : 'Nothing was noticed so far.'}</p>
                )}
                {counts.length > 0 && (
                  <ul className="list-disc pl-5">
                    {counts.map(({ type, severity, count }) => (
                      <li key={`${type}-${severity}`}>
                        {cameraEventLabel(type)}: {count}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              {counts.length > 0 && (
                <Badge variant={open ? 'warning' : 'success'}>{open ? `${open} to check` : 'Checked'}</Badge>
              )}
            </div>
            {!reason && (
              <Button
                variant="outline"
                className="self-start print:hidden"
                nativeButton={false}
                render={<Link href={`${getProfileHref(report)}?${query}`} />}
              >
                See the pictures
              </Button>
            )}
          </li>
        );
      })}
    </LineList>
  );
}
