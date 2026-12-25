import { FileDropArt } from '@/components/fileDropArt';
import { LookingFor } from '@/components/lookingFor';
import { Panel } from '@/components/panel';
import { Skeleton } from '@/components/ui/skeleton';

import { READING_LABELS } from '../resumeFile';

/** Stands where the details of a resume will be, while the AI reads it. */
export function ReadingPanel() {
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <Panel as="div" tone="mint" className="flex-row flex-wrap items-center gap-5 border-primary">
        <FileDropArt isReading />
        <div className="flex min-w-0 flex-[1_1_13.75rem] flex-col gap-2">
          <div role="status" className="flex flex-col gap-2">
            <h2>AI is reading the resume…</h2>
            <p>The details show here when it is ready. You can check another resume meanwhile.</p>
          </div>
          <LookingFor labels={READING_LABELS} />
        </div>
      </Panel>
      {/* The shape of the form that comes next. */}
      <div aria-hidden className="flex flex-col gap-5">
        {['w-24', 'w-16', 'w-20', 'w-28'].map((width) => (
          <div key={width} className="flex flex-col gap-2">
            <Skeleton className={`h-4 ${width}`} />
            <Skeleton className="h-12 rounded-lg" />
          </div>
        ))}
      </div>
    </div>
  );
}
