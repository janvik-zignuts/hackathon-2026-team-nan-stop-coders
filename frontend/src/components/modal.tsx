'use client';

import type { ComponentProps, ReactNode } from 'react';

import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';

type ModalProps = Pick<ComponentProps<typeof Dialog>, 'open' | 'onOpenChange'> & {
  title: string;
  description?: string;
  children: ReactNode;
  /** For the panel, such as another width. */
  className?: string;
};

/** Controlled dialog for product content. The caller owns `open`. */
export function Modal({ open, onOpenChange, title, description, children, className }: ModalProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className={className}>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          {description && <DialogDescription>{description}</DialogDescription>}
        </DialogHeader>
        {children}
      </DialogContent>
    </Dialog>
  );
}
