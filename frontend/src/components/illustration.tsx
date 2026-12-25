import type { ComponentProps } from 'react';

import { cn } from '@/lib/utils';

export type IllustrationName =
  | 'avatar-anaya'
  | 'avatar-kabir'
  | 'avatar-ritu'
  | 'field-commerce'
  | 'field-design'
  | 'field-education'
  | 'field-engineering'
  | 'field-healthcare'
  | 'field-it'
  | 'field-law'
  | 'field-management'
  | 'field-marketing'
  | 'file-drop'
  | 'three-computers';

type IllustrationProps = Omit<ComponentProps<'img'>, 'src' | 'width' | 'height'> & {
  name: IllustrationName;
  /** Width in pixels. The height follows the picture. */
  size?: number;
};

/** A picture from `public/illustrations`. Decorative unless it gets an `alt`. */
export function Illustration({ name, size = 112, alt = '', className, ...props }: IllustrationProps) {
  return (
    // A plain img: next/image does not optimise SVG.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      {...props}
      src={`/illustrations/${name}.svg`}
      alt={alt}
      width={size}
      className={cn('h-auto max-w-full shrink-0', name.startsWith('avatar-') && 'rounded-full', className)}
    />
  );
}
