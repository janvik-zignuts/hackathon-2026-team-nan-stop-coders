'use client';

import Link from 'next/link';
import { useEffect, useRef } from 'react';

import { buttonVariants } from '@/components/ui/button';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { NAV_LINKS } from '../content';

const linkClass = 'flex min-h-11 items-center rounded-full px-4 font-bold transition-colors hover:bg-muted';

/** The menu on phones and tablets: a native disclosure that also closes on Escape, a choice or a click outside. */
export function LandingMenu() {
  const menu = useRef<HTMLDetailsElement>(null);
  const button = useRef<HTMLElement>(null);

  const close = () => {
    if (menu.current) menu.current.open = false;
  };

  useEffect(() => {
    const handlePointerDown = (event: PointerEvent) => {
      if (menu.current?.open && !event.composedPath().includes(menu.current)) menu.current.open = false;
    };
    document.addEventListener('pointerdown', handlePointerDown);
    return () => document.removeEventListener('pointerdown', handlePointerDown);
  }, []);

  return (
    <details
      ref={menu}
      className="relative ms-auto lg:hidden"
      onKeyDown={(event) => {
        if (event.key !== 'Escape' || !menu.current?.open) return;
        close();
        button.current?.focus();
      }}
    >
      <summary
        ref={button}
        className={buttonVariants({
          variant: 'outline',
          className: 'cursor-pointer list-none [&::-webkit-details-marker]:hidden',
        })}
      >
        Menu
      </summary>
      <nav
        aria-label="Main"
        className="absolute end-0 top-13 z-10 w-65 rounded-lg border bg-popover p-2 text-popover-foreground shadow-lg"
      >
        <ul>
          {NAV_LINKS.map(({ href, label }) => (
            <li key={href}>
              <a href={href} className={linkClass} onClick={close}>
                {label}
              </a>
            </li>
          ))}
          <li>
            <Link href={LOGIN_PATHS.organisation} className={linkClass}>
              Log in
            </Link>
          </li>
          <li>
            <Link href="/register" className={linkClass}>
              Register
            </Link>
          </li>
        </ul>
      </nav>
    </details>
  );
}
