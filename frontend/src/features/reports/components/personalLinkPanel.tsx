'use client';

import { CopyIcon, LinkIcon } from 'lucide-react';

import { Panel } from '@/components/panel';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { copyLink } from '@/lib/copyLink';
import { formatDay } from '@/lib/formatDate';
import { notify } from '@/lib/notify';

import { useCreatePersonalLink } from '../api/hooks/useCreatePersonalLink';
import { getFirstName } from '../labels';

/** For a candidate who cannot find the email. The API shows each link only once. */
export function PersonalLinkPanel({ applicationId, name }: { applicationId: string; name: string }) {
  const createLink = useCreatePersonalLink();
  const link = createLink.data;
  return (
    <Panel aria-labelledby="link-title">
      <h2 id="link-title">Personal link</h2>
      <p>
        Opens the page of {getFirstName(name)}, without an account. Give it to nobody else. Links that were sent before
        keep working.
      </p>
      {link ? (
        <>
          <TextInput
            label="Link"
            hideLabel
            value={link.url}
            readOnly
            onFocus={(event) => event.target.select()}
            description={`Works until ${formatDay(link.expires_at)}. Copy it now: it is shown only once.`}
          />
          <Button type="button" className="self-start" onClick={() => void copyLink(link.url)}>
            <CopyIcon aria-hidden />
            Copy link
          </Button>
        </>
      ) : (
        <Button
          type="button"
          variant="outline"
          className="self-start"
          disabled={createLink.isPending}
          aria-busy={createLink.isPending}
          onClick={() => createLink.mutate(applicationId, { onError: ({ message }) => notify.danger(message) })}
        >
          <LinkIcon aria-hidden />
          {createLink.isPending ? 'Creating…' : 'Create a link'}
        </Button>
      )}
    </Panel>
  );
}
