import { LineList } from '@/components/lineList';
import { StageBadges } from '@/components/stageBadges';
import { TextLink } from '@/components/textLink';
import type { Stage } from '@/lib/candidateStage';

/** Someone who needs the reader to do something, as the API sends it. */
export type WaitingItem = {
  application_id: string;
  campaign_id: string;
  campaign_name: string;
  job_title: string;
  name: string;
  stage: Stage;
  on_hold: boolean;
  /** `text` is ready to show, such as "Check 2 warnings". */
  next_action: { text: string };
};

/** People with what each of them needs. */
export function WaitingList({ items }: { items: readonly WaitingItem[] }) {
  return (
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
  );
}
