'use client';

import Link from 'next/link';
import type { ReactNode } from 'react';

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

export type SidebarItem = { href: string; label: string; icon?: NavIconName };

type AppSidebarProps = {
  items: readonly SidebarItem[];
  currentHref?: string;
  /** Shown under the product name. */
  subtitle?: ReactNode;
  /** Bottom of the panel. Style the collapsed state with `group-data-[collapsible=icon]:`. */
  footer?: ReactNode;
};

/** Floating main menu that collapses to icons, and opens as a drawer on phones. Use inside `SidebarProvider`. */
export function AppSidebar({ items, currentHref, subtitle, footer }: AppSidebarProps) {
  const { state, isMobile, setOpenMobile } = useSidebar();
  const isExpanded = isMobile || state === 'expanded';
  const toggleLabel = isExpanded ? 'Collapse menu' : 'Expand menu';

  return (
    <Sidebar variant="floating" collapsible="icon">
      <SidebarHeader className="gap-1 px-3 pt-4 group-data-[collapsible=icon]:items-center">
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
        {subtitle && (
          <p className="px-1 text-sm wrap-break-word text-muted-foreground group-data-[collapsible=icon]:sr-only">
            {subtitle}
          </p>
        )}
      </SidebarHeader>
      <SidebarContent className="px-3 py-3">
        <nav aria-label="Main">
          <SidebarMenu className="gap-1 group-data-[collapsible=icon]:items-center">
            {items.map(({ href, label, icon }) => {
              const isCurrent = href === currentHref;
              return (
                <SidebarMenuItem key={href}>
                  <SidebarMenuButton
                    render={<Link href={href} />}
                    isActive={isCurrent}
                    aria-current={isCurrent ? 'page' : undefined}
                    tooltip={label}
                    onClick={() => setOpenMobile(false)}
                    className="nav-link h-11 gap-3 rounded-full px-4 text-base font-bold group-data-[collapsible=icon]:size-11! group-data-[collapsible=icon]:justify-center group-data-[collapsible=icon]:p-0! hover:bg-muted data-active:bg-sun-soft data-active:font-bold data-active:text-sun-foreground data-active:hover:bg-sun-soft data-active:hover:text-sun-foreground [&_svg]:size-5"
                  >
                    {icon && <NavIcon name={icon} />}
                    <span className="group-data-[collapsible=icon]:sr-only">{label}</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              );
            })}
          </SidebarMenu>
        </nav>
      </SidebarContent>
      {footer && <SidebarFooter className="p-3 group-data-[collapsible=icon]:items-center">{footer}</SidebarFooter>}
    </Sidebar>
  );
}
