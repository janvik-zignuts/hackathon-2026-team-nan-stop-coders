import { MailIcon } from 'lucide-react';
import Link from 'next/link';

import { Logo } from '@/components/logo';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { NAV_LINKS } from '../content';
import { BackToTop } from './backToTop';
import { Container } from './landingSection';

const titleClass = 'text-sm font-extrabold tracking-widest text-primary uppercase md:text-sm';
const linkClass =
  'inline-flex min-h-11 items-center font-bold text-muted-foreground underline-offset-4 transition-[color,translate] hover:translate-x-1 hover:text-primary hover:underline motion-reduce:transition-none';

/** The menu has room for the main sections only. */
const SECTION_LINKS = [
  ...NAV_LINKS,
  { href: '#ask', label: 'The interviewers' },
  { href: '#control', label: 'Your team in control' },
];

const ORGANISATION_LINKS = [
  { href: '/register', label: 'Register' },
  { href: LOGIN_PATHS.organisation, label: 'Log in' },
];

export function LandingFooter() {
  return (
    <footer className="border-t bg-muted">
      <Container className="pt-14 md:pt-18">
        <div className="grid gap-x-12 gap-y-10 sm:grid-cols-2 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_minmax(0,1fr)_minmax(0,1.5fr)]">
          <div className="flex flex-col items-start gap-4">
            <Logo isLive className="text-[1.56rem]" />
            <p className="max-w-72 text-muted-foreground">
              Online tests and AI interviews for hiring teams in any field. You decide who to hire.
            </p>
          </div>
          <nav aria-labelledby="footer-product">
            <h2 id="footer-product" className={titleClass}>
              Product
            </h2>
            <ul className="mt-3">
              {SECTION_LINKS.map(({ href, label }) => (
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
            <ul className="mt-3">
              {ORGANISATION_LINKS.map(({ href, label }) => (
                <li key={href}>
                  <Link href={href} className={linkClass}>
                    {label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
          <div className="self-start rounded-xl bg-background p-6">
            <span className="mb-4 flex size-12 items-center justify-center rounded-lg bg-sun text-sun-foreground">
              <MailIcon aria-hidden className="size-6" />
            </span>
            <h2 className="text-lg md:text-lg">For candidates</h2>
            <p className="mt-2 text-muted-foreground">
              Coming for an interview? You do not need an account. Open the link in your email.
            </p>
          </div>
        </div>
        {/* The space at the end keeps the floating button clear of the text. */}
        <div className="mt-12 flex flex-wrap items-center justify-between gap-x-10 gap-y-2 border-t py-6 pe-20 text-sm text-muted-foreground">
          {/* Written out: reading the clock would stop this page from being static. */}
          <p>© 2026 Verviq AI</p>
          <p>The AI never hires or rejects anyone.</p>
        </div>
      </Container>
      <BackToTop />
    </footer>
  );
}
