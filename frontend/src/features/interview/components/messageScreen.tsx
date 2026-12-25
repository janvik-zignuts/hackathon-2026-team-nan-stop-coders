import type { ReactNode } from 'react';

import { StatusArt } from '@/components/statusArt';

type MessageScreenProps = {
  icon: ReactNode;
  title: string;
  text: ReactNode;
  /** `alert` for a problem, `status` while waiting. */
  role?: 'alert' | 'status';
  isWaiting?: boolean;
  children?: ReactNode;
};

/** A centred screen that waits for something or reports a result. */
export function MessageScreen({ icon, title, text, role, isWaiting = false, children }: MessageScreenProps) {
  return (
    <div role={role} className="m-auto flex max-w-md flex-col items-center gap-5 text-center">
      <StatusArt icon={icon} isPulsing={isWaiting} />
      <h1>{title}</h1>
      <p className="text-muted-foreground">{text}</p>
      {children}
    </div>
  );
}
