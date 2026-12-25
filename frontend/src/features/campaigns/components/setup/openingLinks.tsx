import { TextLink } from '@/components/textLink';
import { getOpeningPath } from '@/lib/openingPath';
import { Can } from '@/lib/rbac/can';

// Both open a new tab, because the campaign may hold changes that are not saved yet.

export function OpeningsLink() {
  return (
    <TextLink href="/openings" target="_blank">
      Go to Openings<span className="sr-only"> (opens in a new tab)</span>
    </TextLink>
  );
}

export function EditOpeningLink({ id, title }: { id: string; title: string }) {
  return (
    <Can permissions={['campaigns.update']}>
      <TextLink href={getOpeningPath(id)} target="_blank" className="self-start">
        Edit in Openings<span className="sr-only">: {title} (opens in a new tab)</span>
      </TextLink>
    </Can>
  );
}
