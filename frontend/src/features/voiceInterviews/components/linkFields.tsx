import { CopyIcon } from 'lucide-react';

import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { copyText } from '@/lib/copyText';

import type { InvitationLink } from '../types';

/** The page where a candidate types the code. The link says which site they use: it can differ from this one. */
const getCodePage = (link: InvitationLink) => new URL('/interview', link.url).href;

/** The link of an invitation, its code and where to type it, each with its own Copy button. */
export function LinkFields({ link }: { link: InvitationLink }) {
  const fields = [
    { name: 'Link', label: 'Interview link', value: link.url },
    { name: 'Code', label: 'Code, for someone who cannot open the link', value: link.code },
    { name: 'Code page', label: 'Page where they type the code', value: getCodePage(link) },
  ];
  return (
    <div className="flex flex-col gap-4">
      {fields.map(({ name, label, value }) => (
        <TextInput
          key={name}
          label={label}
          value={value}
          readOnly
          className="pr-26"
          onFocus={(event) => event.target.select()}
          endAction={
            <Button
              type="button"
              variant="ghost"
              aria-label={`Copy ${name.toLowerCase()}`}
              className="px-3"
              onClick={() => void copyText(value, name)}
            >
              <CopyIcon aria-hidden />
              Copy
            </Button>
          }
        />
      ))}
    </div>
  );
}
