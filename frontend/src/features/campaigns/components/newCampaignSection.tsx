'use client';

import { LoaderCircleIcon } from 'lucide-react';
import { useRouter } from 'next/navigation';

import { AsyncContent } from '@/components/asyncContent';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useCreateCampaign } from '../api/hooks/useCreateCampaign';
import { useTemplates } from '../api/hooks/useTemplates';
import { errorText, stepLabels } from '../display';

export function NewCampaignSection() {
  const router = useRouter();
  const templates = useTemplates();
  const create = useCreateCampaign();

  return (
    <>
      <PageHeader
        title="Create a campaign"
        description="Start from a template. You can change everything before you publish."
        backLink={{ href: '/campaigns', label: 'Back to campaigns' }}
      />
      <AsyncContent
        data={templates.data}
        error={templates.error}
        onRetry={() => void templates.refetch()}
        loadingLabel="Loading templates…"
      >
        {({ items }) => (
          <ul className="grid grid-cols-[repeat(auto-fit,minmax(min(18rem,100%),1fr))] gap-4">
            {items.map((template) => {
              const isChosen = create.variables === template.code && (create.isPending || create.isSuccess);
              return (
                <li key={template.code}>
                  <Panel as="article" className="h-full">
                    <h2>{template.title}</h2>
                    <p>{template.notes}</p>
                    <ul className="text-muted-foreground">
                      {template.steps.map((step) => (
                        <li key={step.kind}>
                          {stepLabels[step.kind]}, {step.minutes} minutes, {step.weight}% of the score
                        </li>
                      ))}
                    </ul>
                    <Button
                      type="button"
                      className="mt-auto max-sm:w-full"
                      // One draft only, however often the button is pressed.
                      disabled={create.isPending || create.isSuccess}
                      aria-busy={isChosen}
                      onClick={() =>
                        create.mutate(template.code, {
                          onSuccess: (campaign) => router.replace(`/campaigns/${campaign.id}/setup`),
                          onError: (error) => notify.danger(errorText(error)),
                        })
                      }
                    >
                      {isChosen && <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />}
                      Use this template
                      <span className="sr-only">: {template.title}</span>
                    </Button>
                  </Panel>
                </li>
              );
            })}
          </ul>
        )}
      </AsyncContent>
    </>
  );
}
