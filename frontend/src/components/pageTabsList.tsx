import type { ReactNode } from 'react';

import { TabsList, TabsTrigger } from '@/components/ui/tabs';

type PageTabsListProps = {
  /** Names the tabs for screen readers, such as "Billing sections". */
  label: string;
  tabs: readonly {
    value: string;
    label: string;
    /** Extra content after the label, such as a count. */ extra?: ReactNode;
  }[];
};

/** The underlined tabs of a page. Put it inside `Tabs`, before one `TabsContent` for each tab. */
export function PageTabsList({ label, tabs }: PageTabsListProps) {
  return (
    <TabsList
      variant="line"
      aria-label={label}
      className="w-full justify-start gap-2 overflow-x-auto border-b p-0 group-data-horizontal/tabs:h-auto"
    >
      {tabs.map(({ value, label: text, extra }) => (
        <TabsTrigger
          key={value}
          value={value}
          className="h-11 flex-none px-4 text-base font-bold after:h-[3px] after:bg-primary group-data-horizontal/tabs:after:bottom-0 data-active:text-primary"
        >
          {text}
          {extra}
        </TabsTrigger>
      ))}
    </TabsList>
  );
}
