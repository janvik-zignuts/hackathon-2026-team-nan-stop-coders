import { ArrowLeftIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { Button } from '@/components/ui/button';

type StepFooterProps = {
  /** "Up next", or "Final step" on the last one. */
  label?: string;
  title: string;
  text: string;
  /** Above the buttons: what went wrong, or what is still missing. */
  notice?: ReactNode;
  /** Left out when there is no way back. */
  onBack?: () => void;
  isBackDisabled?: boolean;
  /** The buttons that go on. */
  children: ReactNode;
};

/** The bar with the buttons of a step. It stays in reach while the step scrolls, except on very low screens. */
export function StepFooter({
  label = 'Up next',
  title,
  text,
  notice,
  onBack,
  isBackDisabled = false,
  children,
}: StepFooterProps) {
  return (
    <div
      data-step-footer
      className="sticky bottom-3 z-10 mt-auto flex flex-col gap-3 rounded-xl border bg-background p-4 panel:px-6 short:static"
    >
      {notice}
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <div className="min-w-0 flex-1 basis-60 max-panel:hidden">
          <p className="text-sm font-bold text-muted-foreground">{label}</p>
          <p>
            <strong>{title}.</strong> {text}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3 max-panel:w-full">
          {onBack && (
            <Button type="button" variant="outline" size="lg" disabled={isBackDisabled} onClick={onBack}>
              <ArrowLeftIcon aria-hidden />
              Back
            </Button>
          )}
          {children}
        </div>
      </div>
    </div>
  );
}
