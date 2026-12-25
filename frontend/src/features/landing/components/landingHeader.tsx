import Link from 'next/link';

import { Logo } from '@/components/logo';
import { Button } from '@/components/ui/button';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { NAV_LINKS } from '../content';
import { LandingMenu } from './landingMenu';
import { Container } from './landingSection';

export function LandingHeader() {
  return (
    <header>
      <Container className="flex min-h-16 items-center gap-2 lg:min-h-20">
        <a href="#main" aria-label="Verviq AI, top of the page" className="py-2">
          <Logo isLive className="text-[1.56rem]" />
        </a>
        <nav aria-label="Main" className="ms-auto hidden lg:block">
          <ul className="flex gap-1">
            {NAV_LINKS.map(({ href, label }) => (
              <li key={href}>
                <a
                  href={href}
                  className="flex min-h-11 items-center rounded-full px-3 font-bold transition-colors hover:bg-muted xl:px-4"
                >
                  {label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <Button
          variant="outline"
          nativeButton={false}
          render={<Link href={LOGIN_PATHS.organisation} />}
          className="hidden lg:inline-flex"
        >
          Log in
        </Button>
        <Button nativeButton={false} render={<Link href="/register" />} className="hidden lg:inline-flex">
          Register
        </Button>
        <LandingMenu />
      </Container>
    </header>
  );
}
