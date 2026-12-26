'use client';

import { ChevronDownIcon, LockIcon } from 'lucide-react';
import Link from 'next/link';
import { useId, useState, type ReactNode } from 'react';

import { NavIcon, type NavIconName } from '@/components/layout/navIcon';
import { Logo } from '@/components/logo';
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarTrigger,
  useSidebar,
} from '@/components/ui/sidebar';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { cn } from '@/lib/utils';

type SidebarGroup = { label: string; icon?: NavIconName };

export type SidebarItem = {
  href: string;
  label: string;
  icon?: NavIconName;
  /** Neighbours with the same group label show together under it. */
  group?: SidebarGroup;
  /** Locks the entry: it links to `href` instead of its own page, and `hint` says why or what to do. */
  lock?: { href: string; hint: string };
};

type Entry = { group?: SidebarGroup; items: SidebarItem[] };

/** One entry for each single item and for each group. */
function toEntries(items: readonly SidebarItem[]): Entry[] {
  const entries: Entry[] = [];
  for (const item of items) {
    const last = entries.at(-1);
    if (item.group && last?.group?.label === item.group.label) last.items.push(item);
    else entries.push({ group: item.group, items: [item] });
  }
  return entries;
}

const ENTRY =
  'nav-link h-11 gap-3 rounded-full px-4 text-base font-bold group-data-[collapsible=icon]:size-11! group-data-[collapsible=icon]:justify-center group-data-[collapsible=icon]:p-0! hover:bg-muted data-active:bg-sun-soft data-active:font-bold data-active:text-sun-foreground data-active:hover:bg-sun-soft data-active:hover:text-sun-foreground [&_svg]:size-5';

function NavEntry({ item, isCurrent, className }: { item: SidebarItem; isCurrent: boolean; className?: string }) {
  const { setOpenMobile, state, isMobile } = useSidebar();
  const { label, lock } = item;
  // The hint also shows beside the open menu; collapsed to icons, it has to name the entry too.
  const lockTooltip = lock && {
    children: state === 'collapsed' ? `${label}: ${lock.hint}` : lock.hint,
    hidden: isMobile,
  };

  return (
    <SidebarMenuItem>
      <SidebarMenuButton
        render={<Link href={lock?.href ?? item.href} />}
        isActive={isCurrent}
        aria-current={isCurrent ? 'page' : undefined}
        tooltip={lockTooltip ?? label}
        onClick={() => setOpenMobile(false)}
        className={cn(ENTRY, lock && 'relative text-muted-foreground', className)}
      >
        {item.icon && <NavIcon name={item.icon} />}
        <span className={cn('group-data-[collapsible=icon]:sr-only', lock && 'min-w-0 flex-1 truncate')}>{label}</span>
        {lock && (
          <>
            <span className="sr-only">, locked. {lock.hint}</span>
            <LockIcon
              aria-hidden
              className="size-4! group-data-[collapsible=icon]:absolute group-data-[collapsible=icon]:right-1.5 group-data-[collapsible=icon]:bottom-1.5 group-data-[collapsible=icon]:size-2.5! group-data-[collapsible=icon]:stroke-3"
            />
          </>
        )}
      </SidebarMenuButton>
    </SidebarMenuItem>
  );
}

/** A named part of the menu that opens and closes. The collapsed menu always shows its items, as icons. */
function NavGroup({
  group,
  items,
  currentHref,
}: {
  group: SidebarGroup;
  items: readonly SidebarItem[];
  currentHref?: string;
}) {
  const [isOpen, setIsOpen] = useState(true);
  const listId = useId();
  const hasCurrent = items.some(({ href }) => href === currentHref);

  return (
    <SidebarMenuItem>
      <SidebarMenuButton
        type="button"
        aria-expanded={isOpen}
        aria-controls={listId}
        // While it is closed, it marks the place of the current page inside it.
        isActive={!isOpen && hasCurrent}
        onClick={() => setIsOpen((open) => !open)}
        className={cn(ENTRY, 'h-auto min-h-11 py-2 group-data-[collapsible=icon]:hidden')}
      >
        {group.icon && <NavIcon name={group.icon} />}
        <span className="min-w-0 flex-1 leading-tight">{group.label}</span>
        <ChevronDownIcon
          aria-hidden
          className={cn('transition-transform motion-reduce:transition-none', !isOpen && '-rotate-90')}
        />
      </SidebarMenuButton>
      <SidebarMenu
        id={listId}
        aria-label={group.label}
        className={cn(
          'mt-1 ml-4 w-auto gap-1 border-l pl-1 group-data-[collapsible=icon]:mt-0 group-data-[collapsible=icon]:ml-0 group-data-[collapsible=icon]:flex group-data-[collapsible=icon]:items-center group-data-[collapsible=icon]:border-l-0 group-data-[collapsible=icon]:pl-0',
          !isOpen && 'hidden',
        )}
      >
        {items.map((item) => (
          <NavEntry key={item.href} item={item} isCurrent={item.href === currentHref} className="gap-2 px-3" />
        ))}
      </SidebarMenu>
    </SidebarMenuItem>
  );
}

type AppSidebarProps = {
  items: readonly SidebarItem[];
  currentHref?: string;
  /** Bottom of the panel. Style the collapsed state with `group-data-[collapsible=icon]:`. */
  footer?: ReactNode;
};

/** Floating main menu that collapses to icons, and opens as a drawer on phones. Use inside `SidebarProvider`. */
export function AppSidebar({ items, currentHref, footer }: AppSidebarProps) {
  const { state, isMobile } = useSidebar();
  const isExpanded = isMobile || state === 'expanded';
  const toggleLabel = isExpanded ? 'Collapse menu' : 'Expand menu';

  return (
    <Sidebar variant="floating" collapsible="icon">
      <SidebarHeader className="px-3 pt-4 group-data-[collapsible=icon]:items-center">
        <div className="flex items-center justify-between gap-2 group-data-[collapsible=icon]:flex-col">
          <Logo isIdle className="px-1" wordmarkClassName="group-data-[collapsible=icon]:sr-only" />
          {/* The icon alone does not say what it does, so its name also shows on hover and keyboard focus. */}
          {!isMobile && (
            <Tooltip>
              <TooltipTrigger
                render={
                  <SidebarTrigger
                    className="aria-expanded:bg-transparent aria-expanded:hover:bg-muted"
                    aria-label={toggleLabel}
                    aria-expanded={isExpanded}
                  />
                }
              />
              <TooltipContent side="right">{toggleLabel}</TooltipContent>
            </Tooltip>
          )}
        </div>
      </SidebarHeader>
      <SidebarContent className="px-3 py-3">
        <nav aria-label="Main">
          <SidebarMenu className="gap-1 group-data-[collapsible=icon]:items-center">
            {toEntries(items).map(({ group, items: entryItems }) =>
              group ? (
                <NavGroup key={group.label} group={group} items={entryItems} currentHref={currentHref} />
              ) : (
                entryItems.map((item) => <NavEntry key={item.href} item={item} isCurrent={item.href === currentHref} />)
              ),
            )}
          </SidebarMenu>
        </nav>
      </SidebarContent>
      {footer && <SidebarFooter className="p-3 group-data-[collapsible=icon]:items-center">{footer}</SidebarFooter>}
    </Sidebar>
  );
}
