import { ArrowUpIcon } from 'lucide-react';
import Link from 'next/link';

import { Logo } from '@/components/logo';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { NAV_LINKS } from '../content';
import { Container } from './landingSection';

const titleClass = 'text-lg md:text-lg';
const linkClass =
  'inline-flex min-h-11 items-center gap-2 underline-offset-4 hover:underline focus-visible:outline-primary-foreground';

export function LandingFooter() {
  return (
    <footer className="bg-primary-hover text-primary-foreground">
      <Container className="pt-14 pb-6 md:pt-18">
        <div className="grid gap-x-12 gap-y-10 sm:grid-cols-2 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)_minmax(0,1fr)_minmax(0,1.4fr)]">
          <div className="flex flex-col items-start gap-4">
            <Logo tone="onPrimary" className="text-[1.56rem]" />
            <p className="max-w-80">Three AI interviewers ask. You decide who to hire.</p>
          </div>
          <nav aria-labelledby="footer-product">
            <h2 id="footer-product" className={titleClass}>
              Product
            </h2>
            <ul className="mt-2">
              {NAV_LINKS.map(({ href, label }) => (
                <li key={href}>
                  <a href={href} className={linkClass}>
                    {label}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
          <nav aria-labelledby="footer-organisations">
            <h2 id="footer-organisations" className={titleClass}>
              For organisations
            </h2>
            <ul className="mt-2">
              <li>
                <Link href="/register" className={linkClass}>
                  Register
                </Link>
              </li>
              <li>
                <Link href={LOGIN_PATHS.organisation} className={linkClass}>
                  Log in
                </Link>
              </li>
            </ul>
          </nav>
          <div>
            <h2 className={titleClass}>For candidates</h2>
            <p className="mt-4 max-w-80">
              Coming for an interview? You do not need an account. Open the link in your invite.
            </p>
          </div>
        </div>
        <div className="mt-12 flex flex-wrap items-center justify-between gap-x-10 gap-y-2 border-t border-primary-foreground/25 pt-4">
          {/* Written out: reading the clock would stop this page from being static. */}
          <p>© 2026 Verviq AI</p>
          {/* "#top" is the top of the page in every browser and in Lenis. It needs no element with that id. */}
          <a href="#top" className={`${linkClass} font-bold`}>
            Back to top
            <ArrowUpIcon aria-hidden className="size-5" />
          </a>
        </div>
      </Container>
    </footer>
  );
}
