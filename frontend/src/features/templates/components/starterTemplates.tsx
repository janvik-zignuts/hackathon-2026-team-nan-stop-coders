import { Illustration, type IllustrationName } from '@/components/illustration';
import { Panel, type PanelTone } from '@/components/panel';
import { Button } from '@/components/ui/button';

import type { StarterTemplate } from '../types';

const fieldDisplay: Record<StarterTemplate['field'], { illustration: IllustrationName; tone: PanelTone }> = {
  it: { illustration: 'field-it', tone: 'mint' },
  marketing: { illustration: 'field-marketing', tone: 'sun' },
};

type StarterTemplatesProps = { starters: StarterTemplate[]; onUse: (starter: StarterTemplate) => void };

export function StarterTemplates({ starters, onUse }: StarterTemplatesProps) {
  return (
    <section aria-labelledby="starters-title" className="flex flex-col gap-4">
      <h2 id="starters-title">Start from a ready-made template</h2>
      <ul className="grid grid-cols-[repeat(auto-fit,minmax(min(18.75rem,100%),1fr))] gap-4">
        {starters.map((starter) => {
          const { illustration, tone } = fieldDisplay[starter.field];
          return (
            <li key={starter.id}>
              <Panel as="div" tone={tone} className="h-full flex-row items-center">
                <Illustration name={illustration} size={80} />
                <div className="flex min-w-0 flex-1 flex-col gap-2">
                  <h3>{starter.name}</h3>
                  <p>{starter.description}</p>
                  <Button type="button" variant="outline" className="self-start" onClick={() => onUse(starter)}>
                    Use this<span className="sr-only">: {starter.name}</span>
                  </Button>
                </div>
              </Panel>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
