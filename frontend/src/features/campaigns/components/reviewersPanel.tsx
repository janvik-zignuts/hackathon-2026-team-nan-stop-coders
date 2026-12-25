'use client';

import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { Modal, ModalCancel, ModalFooter } from '@/components/modal';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useReviewerOptions } from '../api/hooks/useReviewerOptions';
import { useSaveReviewers } from '../api/hooks/useSaveReviewers';
import { errorText } from '../display';
import type { Campaign, Setup } from '../types';

type ReviewersPanelProps = { campaign: Campaign; reviewers: Setup['reviewers'] };

/** Teammates who rate the candidates. An interviewer sees only the campaigns they are chosen for. */
export function ReviewersPanel({ campaign, reviewers }: ReviewersPanelProps) {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <Panel aria-labelledby="reviewers-title">
      <h2 id="reviewers-title">Who rates the candidates</h2>
      <p>
        {reviewers.length
          ? reviewers.map((person) => person.name).join(', ')
          : 'Nobody yet. Interviewers see this campaign only after you choose them.'}
      </p>
      <Button type="button" variant="outline" className="self-start max-sm:w-full" onClick={() => setIsOpen(true)}>
        Choose teammates
      </Button>
      <Modal
        open={isOpen}
        onOpenChange={setIsOpen}
        title="Who rates the candidates?"
        description="They read the answers and rate every skill. They do not decide."
      >
        {isOpen && <Choose campaignId={campaign.id} reviewers={reviewers} onDone={() => setIsOpen(false)} />}
      </Modal>
    </Panel>
  );
}

type ChooseProps = { campaignId: string; reviewers: Setup['reviewers']; onDone: () => void };

function Choose({ campaignId, reviewers, onDone }: ChooseProps) {
  const options = useReviewerOptions(campaignId);
  const save = useSaveReviewers(campaignId);
  const [chosen, setChosen] = useState<ReadonlySet<string>>(() => new Set(reviewers.map(({ id }) => id)));

  const toggle = (id: string) => {
    const next = new Set(chosen);
    if (!next.delete(id)) next.add(id);
    setChosen(next);
  };

  return (
    <AsyncContent
      data={options.data}
      error={options.error}
      onRetry={() => void options.refetch()}
      loadingLabel="Loading your team…"
    >
      {({ items }) => (
        <>
          {items.length ? (
            <fieldset disabled={save.isPending} className="flex min-w-0 flex-col gap-3 pb-4">
              <legend className="sr-only">Teammates</legend>
              {items.map((person) => (
                <OptionCard
                  key={person.id}
                  checked={chosen.has(person.id)}
                  description={person.roles.join(', ')}
                  onChange={() => toggle(person.id)}
                >
                  {person.name}
                </OptionCard>
              ))}
            </fieldset>
          ) : (
            <p className="pb-4">Nobody in your team can rate candidates yet. Invite an interviewer first.</p>
          )}
          <ModalFooter isBusy={save.isPending}>
            <ModalCancel />
            <Button
              type="button"
              disabled={save.isPending || !items.length}
              onClick={() =>
                // Only people who can still be chosen: the server refuses someone who left.
                save.mutate(
                  items.map(({ id }) => id).filter((id) => chosen.has(id)),
                  {
                    onSuccess: () => {
                      notify.success('Saved.');
                      onDone();
                    },
                    onError: (error) => notify.danger(errorText(error)),
                  },
                )
              }
            >
              {save.isPending ? 'Saving…' : 'Save'}
            </Button>
          </ModalFooter>
        </>
      )}
    </AsyncContent>
  );
}
