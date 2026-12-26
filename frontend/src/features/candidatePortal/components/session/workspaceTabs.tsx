import { PillButton } from '@/components/pillButton';

type WorkspaceTabsProps<T extends string> = {
  tabs: readonly { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
};

/** Phones show one part of a workspace at a time. From the `panel` width on, all parts are there and this is not. */
export function WorkspaceTabs<T extends string>({ tabs, value, onChange }: WorkspaceTabsProps<T>) {
  return (
    <div role="group" aria-label="Show" className="grid auto-cols-fr grid-flow-col gap-2 panel:hidden">
      {tabs.map((tab) => (
        <PillButton
          key={tab.value}
          pressed={tab.value === value}
          className="justify-center px-2"
          onClick={() => onChange(tab.value)}
        >
          {tab.label}
        </PillButton>
      ))}
    </div>
  );
}

/** For a part that belongs to another tab. It stays mounted, so nothing in it is lost. */
export const hiddenOnPhones = (isHidden: boolean) => (isHidden ? 'max-panel:hidden' : undefined);
