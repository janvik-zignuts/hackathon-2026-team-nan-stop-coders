import type { Caption, InterviewInfo } from '../types';
import { RoomFace } from './roomFace';
import { RoomLog } from './roomLog';

type RoomCaptionsProps = {
  captions: Caption[];
  interviewers: InterviewInfo['interviewers'];
  firstName: string;
};

/** Not a live region: the voices already say it. */
export function RoomCaptions({ captions, interviewers, firstName }: RoomCaptionsProps) {
  const last = captions.at(-1);
  return (
    <section aria-label="Captions" className="shrink-0 overflow-hidden">
      <div className="bg-code pr-(--room-side) text-primary-foreground motion-safe:animate-room-strip">
        <RoomLog
          data-glide
          aria-label="What was said"
          tail={`${last?.id} ${last?.text}`}
          className="mx-auto flex h-37 max-w-[calc(860px+3rem)] flex-col gap-3 overflow-y-auto px-5 py-3 -outline-offset-2 focus-visible:outline-primary-foreground lg:h-28 lg:px-6 short:h-20"
        >
          {captions.length === 0 && <li className="my-auto text-lg">Captions appear when someone speaks.</li>}
          {captions.map(({ id, isMine, name, text }) => (
            // `mt-auto` keeps the first lines at the bottom.
            <li key={id} className="flex gap-3.5 first:mt-auto">
              <RoomFace name={isMine ? firstName : name} interviewers={isMine ? [] : interviewers} />
              <div className="min-w-0">
                <p className="text-sm leading-tight font-bold">{isMine ? 'You' : name}</p>
                <p className="text-lg leading-[1.4] break-words lg:text-xl lg:leading-[1.4]">{text}</p>
              </div>
            </li>
          ))}
        </RoomLog>
      </div>
    </section>
  );
}
