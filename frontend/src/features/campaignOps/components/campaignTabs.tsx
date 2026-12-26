'use client';

import { MailIcon, MegaphoneIcon, Trash2Icon, UsersIcon } from 'lucide-react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useRef } from 'react';

import { Badge } from '@/components/ui/badge';
import { useAuth } from '@/lib/auth/useAuth';
import { REVEAL_SELF } from '@/lib/motion/useRevealOnScroll';
import { canAccessPath } from '@/lib/rbac/routes';

import { useWaitingDeletionCount } from '../api/hooks/useWaitingDeletionCount';

const DELETION_REQUESTS = '/campaigns/deletion-requests';

const TABS = [
  { href: '/campaigns', label: 'Campaigns', Icon: MegaphoneIcon },
  { href: '/campaigns/candidates', label: 'All candidates', Icon: UsersIcon },
  { href: '/campaigns/messages', label: 'Messages', Icon: MailIcon },
  { href: DELETION_REQUESTS, label: 'Deletion requests', Icon: Trash2Icon },
] as const;

/** Links between the campaign pages. They look like tabs, but each one is a page with its own address. */
export function CampaignTabs() {
  const pathname = usePathname();
  const { session } = useAuth();
  const waiting = useWaitingDeletionCount();
  const listRef = useRef<HTMLUListElement>(null);

  // On a phone the row scrolls sideways, and the open tab can start outside it.
  useEffect(() => {
    listRef.current?.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }, [pathname]);

  const tabs = TABS.filter(
    ({ href }) => canAccessPath(session, href) && (href !== DELETION_REQUESTS || session?.is_owner),
  );
  // An interviewer can open only the first page.
  if (tabs.length < 2) return null;

  return (
    // Stays still while the page below it changes.
    <nav {...REVEAL_SELF} aria-label="Campaign pages">
      <ul ref={listRef} className="flex gap-2 overflow-x-auto border-b">
        {tabs.map(({ href, label, Icon }) => (
          <li key={href} className="flex-none">
            <Link
              href={href}
              aria-current={href === pathname ? 'page' : undefined}
              className="flex h-12 items-center gap-2 border-b-[3px] border-transparent px-4 font-bold whitespace-nowrap text-muted-foreground transition-colors hover:text-foreground focus-visible:-outline-offset-2 aria-[current=page]:border-primary aria-[current=page]:text-primary"
            >
              <Icon aria-hidden className="size-5 shrink-0" />
              {label}
              {href === DELETION_REQUESTS && !!waiting.data && <Badge variant="warning">{waiting.data} waiting</Badge>}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
