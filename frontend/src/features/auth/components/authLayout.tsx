import Link from 'next/link';
import type { ReactNode } from 'react';

import { Logo } from '@/components/logo';
import { cn } from '@/lib/utils';

type AuthLayoutProps = {
  /** Large text on the brand panel. Not a heading: the form has the page's only h1. */
  headline: string;
  text: string;
  /** A wider, tighter column for a long form, so that it fits one desktop screen. */
  wide?: boolean;
  /** The way out, at the top of the form column. Leave it out where the screen has its own actions. */
  back?: ReactNode;
  children: ReactNode;
};

/** Every signed-out page: brand panel and form side by side from `lg`, one above the other below it. */
export function AuthLayout({ headline, text, wide = false, back, children }: AuthLayoutProps) {
  return (
    <div className="flex min-h-dvh flex-col lg:grid lg:grid-cols-2">
      <header className="relative isolate flex flex-col gap-5 overflow-hidden bg-primary px-5 pt-6 text-primary-foreground sm:max-lg:grid sm:max-lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)] sm:max-lg:gap-x-8 sm:max-lg:px-8 lg:sticky lg:top-0 lg:h-dvh lg:gap-8 lg:px-14 lg:pt-12 short:pb-10">
        <span
          aria-hidden
          className="absolute -bottom-12 -left-15 -z-10 size-32 rounded-full bg-sun lg:-bottom-32 lg:-left-37 lg:size-85"
        />
        <span
          aria-hidden
          className="absolute -right-10 bottom-8 -z-10 size-22 rounded-full bg-coral lg:-top-10 lg:-right-22 lg:bottom-auto lg:size-45"
        />
        <Link href="/" aria-label="Verviq AI home" className="self-start focus-visible:outline-primary-foreground">
          <Logo tone="onPrimary" className="lg:text-[1.755rem]" />
        </Link>
        <div className="flex max-w-130 flex-col gap-4 sm:max-lg:pb-14 lg:mt-auto">
          <p className="text-display-sm font-extrabold text-balance lg:text-display">{headline}</p>
          <p className="hidden text-lg sm:block">{text}</p>
        </div>
        <Interviewers />
      </header>
      <main
        className={cn('flex flex-1 flex-col px-5 pt-7 pb-10 sm:px-8 sm:py-12 lg:px-14', wide && 'sm:py-6 lg:px-10')}
      >
        {back && <div className={cn('mb-6 self-start', wide && 'sm:mb-4')}>{back}</div>}
        {/* `my-auto` centres the form in the height that is left. */}
        <div className={cn('mx-auto my-auto flex w-full max-w-110 flex-col gap-6', wide && 'max-w-150 gap-5')}>
          {children}
        </div>
      </main>
    </div>
  );
}

/** Three AI interviewers at a table. Decoration, so it has no alt text and hides where height is short. */
function Interviewers() {
  return (
    // A plain img: next/image does not optimise SVG, and the file animates itself.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src="/brand/interviewers.svg"
      alt=""
      width={400}
      height={230}
      className="mx-auto h-auto min-h-0 w-full max-w-65 object-contain object-bottom sm:max-lg:col-start-2 sm:max-lg:row-span-2 sm:max-lg:row-start-1 sm:max-lg:max-w-80 sm:max-lg:self-end lg:mt-auto lg:max-w-140 short:hidden"
    />
  );
}
