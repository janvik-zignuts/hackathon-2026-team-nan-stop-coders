import type { LucideIcon } from 'lucide-react';

export type LobbyListItem = { icon: LucideIcon; text: string };

/** Short points, each with its own icon. */
export function LobbyList({ items }: { items: readonly LobbyListItem[] }) {
  return (
    <ul className="flex flex-col gap-4">
      {items.map(({ icon: Icon, text }) => (
        <li key={text} className="flex items-start gap-3">
          <Icon aria-hidden className="size-6 shrink-0 text-primary" />
          <span className="min-w-0">{text}</span>
        </li>
      ))}
    </ul>
  );
}
