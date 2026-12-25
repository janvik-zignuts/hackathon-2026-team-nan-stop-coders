'use client';

import { AsyncContent } from '@/components/asyncContent';
import { BarList } from '@/components/barList';

import { useDiscussions } from '../api/hooks/useDiscussions';

/** The points of the group discussion. They come from their own requests. */
export function DiscussionPoints({ applicationId }: { applicationId: string }) {
  const { data, error, refetch } = useDiscussions(applicationId);
  if (data && !data.length) return null;
  return (
    <section aria-labelledby="discussion-title" className="flex flex-col gap-4">
      <h2 id="discussion-title">Group discussion</h2>
      <AsyncContent
        data={data}
        error={error}
        onRetry={() => void refetch()}
        loadingLabel="Loading the group discussion…"
      >
        {(discussions) =>
          discussions.map(({ id, topic, points }) => (
            <div key={id} className="flex flex-col gap-4">
              {topic && <p className="text-muted-foreground">Topic: {topic}</p>}
              <BarList
                className="grid grid-cols-[repeat(auto-fit,minmax(min(18.75rem,100%),1fr))] gap-x-8 gap-y-3.5 panel:[&>li]:grid-cols-[8.75rem_minmax(0,1fr)_4rem]"
                items={points.map(({ code, name, score }) => ({
                  key: code,
                  label: name,
                  percent: (score / 5) * 100,
                  value: `${score} of 5`,
                  barLabel: `${name} score`,
                }))}
              />
            </div>
          ))
        }
      </AsyncContent>
    </section>
  );
}
