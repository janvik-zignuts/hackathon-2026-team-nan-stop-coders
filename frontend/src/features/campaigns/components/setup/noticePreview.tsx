'use client';

import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { Panel } from '@/components/panel';
import { SelectField } from '@/components/selectField';
import { Button } from '@/components/ui/button';

import { useNotice } from '../../api/hooks/useNotice';
import { stepLabels } from '../../display';
import type { Campaign, Notice } from '../../types';

/** The exact texts that candidates read and accept. They follow from the steps and the monitoring. */
export function NoticePreview({ campaign }: { campaign: Campaign }) {
  const [isOpen, setIsOpen] = useState(false);
  const [jobId, setJobId] = useState(campaign.jobs[0]?.job_id);
  if (!jobId) return null;

  return (
    <Panel aria-labelledby="notice-title">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="notice-title">What candidates read</h2>
        <Button type="button" variant="outline" aria-expanded={isOpen} onClick={() => setIsOpen(!isOpen)}>
          {isOpen ? 'Hide the texts' : 'Read the texts'}
        </Button>
      </div>
      <p>Before they apply, and before each step starts.</p>
      {isOpen && (
        <>
          {campaign.jobs.length > 1 && (
            <SelectField
              label="Job"
              containerClassName="max-w-md"
              value={jobId}
              onValueChange={(next) => next && setJobId(next)}
              options={campaign.jobs.map((job) => ({ value: job.job_id, label: job.title || 'Untitled job' }))}
            />
          )}
          <Notices campaignId={campaign.id} jobId={jobId} />
        </>
      )}
    </Panel>
  );
}

function Notices({ campaignId, jobId }: { campaignId: string; jobId: string }) {
  const notice = useNotice(campaignId, jobId);
  return (
    <AsyncContent
      data={notice.data}
      error={notice.error}
      onRetry={() => void notice.refetch()}
      loadingLabel="Loading the texts…"
    >
      {({ data_notice: dataNotice, steps }) => (
        <div className="flex flex-col gap-4">
          <NoticeBlock label="Before applying" notice={dataNotice} />
          {steps.map((step) => (
            <NoticeBlock key={step.step_id} label={`Before: ${stepLabels[step.kind]}`} notice={step.notice} />
          ))}
        </div>
      )}
    </AsyncContent>
  );
}

function NoticeBlock({ label, notice }: { label: string; notice: Notice }) {
  return (
    <div className="flex flex-col gap-3 rounded-lg border p-4">
      <p className="text-sm text-muted-foreground">{label}</p>
      <h3>{notice.title}</h3>
      {notice.sections.map((section) => (
        <div key={section.heading}>
          <strong>{section.heading}</strong>
          <ul className="list-disc pl-5">
            {section.items.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}
