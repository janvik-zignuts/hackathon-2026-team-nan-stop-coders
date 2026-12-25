'use client';

import { Toaster as Sonner, type ToasterProps } from 'sonner';
import { CircleCheckIcon, InfoIcon, TriangleAlertIcon, OctagonXIcon, Loader2Icon } from 'lucide-react';

// Sonner reads these names for `richColors`. Its error type is the design's danger status.
const statusColours = (type: string, background: string, text: string) => ({
  [`--${type}-bg`]: `var(${background})`,
  [`--${type}-text`]: `var(${text})`,
  [`--${type}-border`]: `color-mix(in srgb, var(${text}) 30%, var(${background}))`,
});

const Toaster = ({ ...props }: ToasterProps) => {
  return (
    <Sonner
      // Light only, like the rest of the app.
      theme="light"
      position="top-right"
      richColors
      closeButton
      className="toaster group"
      icons={{
        success: <CircleCheckIcon className="size-5" />,
        info: <InfoIcon className="size-5" />,
        warning: <TriangleAlertIcon className="size-5" />,
        error: <OctagonXIcon className="size-5" />,
        loading: <Loader2Icon className="size-5 animate-spin" />,
      }}
      style={
        {
          '--normal-bg': 'var(--popover)',
          '--normal-text': 'var(--popover-foreground)',
          '--normal-border': 'var(--border)',
          '--border-radius': 'var(--radius)',
          ...statusColours('success', '--success', '--success-foreground'),
          ...statusColours('info', '--secondary', '--secondary-foreground'),
          ...statusColours('warning', '--warning', '--warning-foreground'),
          ...statusColours('error', '--danger', '--danger-foreground'),
        } as React.CSSProperties
      }
      toastOptions={{
        closeButtonAriaLabel: 'Dismiss notification',
        classNames: {
          toast: 'cn-toast gap-3! py-3! pr-2! text-sm! font-bold!',
          content: 'flex-1',
          // Sonner puts it on the top-left corner. Here it sits inside, at the end.
          closeButton:
            'static! order-last size-8! shrink-0 transform-none! cursor-pointer border-0! bg-transparent! text-current! hover:bg-background/60!',
        },
      }}
      {...props}
    />
  );
};

export { Toaster };
