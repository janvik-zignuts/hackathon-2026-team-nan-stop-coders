'use client';

import { useState } from 'react';

import { Modal } from '@/components/modal';
import { Button } from '@/components/ui/button';
import { stepLabels } from '@/lib/roundKind';

import { getTitle, joinWords } from '../../display';
import type { Position, PositionSetup } from '../../types';
import { useSetupNavigation } from './setupContext';

type PositionSetupViewProps = { campaignId: string; position: Position; setup: PositionSetup };

/** The campaign's copy of the skills, rounds and questions. Read only: they change in the opening. */
export function PositionSetupView({ campaignId, position, setup }: PositionSetupViewProps) {
  const { slots } = useSetupNavigation();
  const [isOpen, setIsOpen] = useState(false);
  const { job_id: jobId, steps } = position;
  const hasQuestions = steps.some(({ kind }) => kind === 'test' || kind === 'interview');
  return (
    <div className="flex flex-col gap-4 border-t pt-4">
      <div className="flex flex-col gap-1">
        <p className="font-bold">Skills</p>
        <ul className="list-disc pl-5 empty:hidden">
          {setup.skills.map(({ id, name, need, weight }) => (
            <li key={id} className="wrap-anywhere">
              {name}: {weight}%{need === 'required' && ', must have'}
            </li>
          ))}
        </ul>
        {!setup.skills.length && <p>None yet</p>}
      </div>
      <div className="flex flex-col gap-1">
        <p className="font-bold">Rounds</p>
        <ol className="list-decimal space-y-1 pl-5 empty:hidden">
          {steps.map(({ id, name, kind, minutes, weight, skill_ids }) => (
            <li key={id} className="wrap-anywhere">
              {name}: {stepLabels[kind]}, {minutes} min, {weight}% of the score
              {kind !== 'group_discussion' && (
                <span className="block text-muted-foreground">
                  Checks{' '}
                  {joinWords(setup.skills.filter((skill) => skill_ids.includes(skill.id)).map((skill) => skill.name)) ||
                    'no skill yet'}
                </span>
              )}
            </li>
          ))}
        </ol>
        {!steps.length && <p>None yet</p>}
      </div>
      {hasQuestions && (
        <>
          <Button type="button" variant="outline" className="self-start" onClick={() => setIsOpen(true)}>
            See the questions<span className="sr-only"> of {getTitle(position)}</span>
          </Button>
          <Modal
            open={isOpen}
            onOpenChange={setIsOpen}
            size="lg"
            title={`Questions of ${getTitle(position)}`}
            description="To change them, edit the opening."
          >
            <div className="pb-5">
              {slots.renderQuestions({ campaignId, jobId, isLocked: setup.is_locked, canEdit: false })}
            </div>
          </Modal>
        </>
      )}
    </div>
  );
}
