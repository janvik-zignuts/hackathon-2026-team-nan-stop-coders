import type { ReactNode, Ref } from 'react';

import { StatusArt } from '@/components/statusArt';

type MessageScreenProps = {
  icon: ReactNode;
  title: string;
  text: ReactNode;
  /** `alert` for a problem, `status` while waiting. */
  role?: 'alert' | 'status';
  isWaiting?: boolean;
  /** To move focus to the title, from `useFocusOnMount`. Leave out `role` then, or it is read twice. */
  titleRef?: Ref<HTMLHeadingElement>;
  children?: ReactNode;
};

/** A centred screen that waits for something or reports a result. */
export function MessageScreen({ icon, title, text, role, isWaiting = false, titleRef, children }: MessageScreenProps) {
  return (
    <div role={role} className="m-auto flex max-w-md flex-col items-center gap-5 text-center">
      <StatusArt icon={icon} isPulsing={isWaiting} />
      <h1 ref={titleRef} tabIndex={titleRef ? -1 : undefined} className="outline-none">
        {title}
      </h1>
      <p className="text-muted-foreground">{text}</p>
      {children}
    </div>
  );
}
