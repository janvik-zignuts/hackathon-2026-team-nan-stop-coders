'use client';

import { useState } from 'react';

import { FileDrop } from '@/components/fileDrop';
import { LineList } from '@/components/lineList';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { ProgressBar } from '@/components/progressBar';
import { TextLink } from '@/components/textLink';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';

import { useUploadResumes } from '../api/hooks/useUploadResumes';
import { findResumeProblem } from '../resumeFile';
import type { ResumeBatchResult, ResumeFileResult } from '../types';

const countResumes = (count: number) => `${count} ${count === 1 ? 'resume' : 'resumes'}`;

const RESULT_DISPLAY = {
  saved: { label: 'Saved', variant: 'success' },
  no_match: { label: 'Nobody found', variant: 'warning' },
  refused: { label: 'Not saved', variant: 'warning' },
} as const satisfies Record<ResumeFileResult['status'], unknown>;

type UploadResumesProps = {
  campaignId: string;
  /** Matching starts by itself after this. */
  onSaved: () => void;
};

export function UploadResumes({ campaignId, onSaved }: UploadResumesProps) {
  const [files, setFiles] = useState<File[]>([]);
  const [result, setResult] = useState<ResumeBatchResult | null>(null);
  const { mutate, isPending, sent, variables } = useUploadResumes(campaignId);

  const upload = (toSend: File[]) =>
    mutate(toSend, {
      onSuccess: (answer) => {
        setResult((before) => ({ ...answer, files: [...(before?.files ?? []), ...answer.files] }));
        if (answer.files.some(({ status }) => status === 'saved')) onSaved();
      },
    });

  if (isPending) {
    const total = variables.length;
    return (
      <div className="flex flex-col gap-3">
        <p role="status" className="font-bold">
          Uploading {countResumes(total)}. {sent} sent so far.
        </p>
        <ProgressBar value={(sent / total) * 100} label={`${sent} of ${countResumes(total)} sent`} />
        <p className="text-muted-foreground">Keep this window open until it is done.</p>
        <ModalFooter isBusy>
          <ModalCancel />
        </ModalFooter>
      </div>
    );
  }

  if (result) return <UploadResults result={result} onSendAgain={() => upload(result.unsent)} />;

  const good = files.filter((file) => !findResumeProblem(file));

  return (
    <div className="flex flex-col gap-4">
      <FileDrop
        title="Choose the resumes"
        description={
          <>
            PDF or DOCX, up to 5 MB each. For example, <strong>meera@mail.example.pdf</strong> goes to the person with
            the email meera@mail.example.
          </>
        }
        accept=".pdf,.docx"
        buttonLabel={files.length ? 'Add more files' : 'Choose files'}
        onFiles={(added) => setFiles([...files, ...added])}
      />
      {files.length > 0 && (
        <>
          <LineList aria-label="Chosen files">
            {files.map((file, index) => {
              const problem = findResumeProblem(file);
              return (
                <li key={`${index}-${file.name}`} className="flex items-center justify-between gap-3">
                  <span className="min-w-0 wrap-anywhere">
                    <strong>{file.name}</strong>
                    {problem && <span className="block text-destructive">{problem}</span>}
                  </span>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    aria-label={`Remove ${file.name}`}
                    onClick={() => setFiles(files.filter((_, at) => at !== index))}
                  >
                    Remove
                  </Button>
                </li>
              );
            })}
          </LineList>
          <p>If someone already has a resume here, the new one replaces it for good.</p>
        </>
      )}
      <ModalFooter>
        <ModalCancel />
        <Button type="button" disabled={!good.length} onClick={() => upload(good)}>
          {good.length ? `Upload ${countResumes(good.length)}` : 'Upload resumes'}
        </Button>
      </ModalFooter>
    </div>
  );
}

function UploadResults({ result, onSendAgain }: { result: ResumeBatchResult; onSendAgain: () => void }) {
  const { files, unsent, problem } = result;
  const saved = files.filter(({ status }) => status === 'saved').length;
  // The ones that need attention come first.
  const sorted = [...files].sort((a, b) => Number(a.status === 'saved') - Number(b.status === 'saved'));

  return (
    <div className="flex flex-col gap-4">
      <p role="status">
        <strong>{countResumes(saved)} saved.</strong>
        {saved > 0 &&
          ' They are now compared with the position. The match shows in the list by itself, in a few minutes.'}
        {files.length > saved && ` ${countResumes(files.length - saved)} not saved.`}
      </p>
      {unsent.length > 0 && (
        <div role="alert" className="flex flex-col items-start gap-3 rounded-lg bg-danger p-4 text-danger-foreground">
          <p className="font-bold">
            {countResumes(unsent.length)} not sent. {problem}
          </p>
          <Button type="button" variant="outline" className="text-foreground" onClick={onSendAgain}>
            Send {unsent.length === 1 ? 'it' : 'them'} again
          </Button>
        </div>
      )}
      {sorted.length > 0 && (
        <LineList aria-label="Result for each file">
          {sorted.map(({ filename, status, reason, application_id }, index) => {
            const { label, variant } = RESULT_DISPLAY[status];
            return (
              <li key={`${index}-${filename}`} className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
                <div className="min-w-0 flex-1 basis-52 wrap-anywhere">
                  <strong>{filename}</strong>
                  {reason && <span className="block">{reason}</span>}
                  {application_id && (
                    <TextLink href={`/reports/${application_id}`} className="block py-1">
                      Open the person
                      <span className="sr-only"> of {filename}</span>
                    </TextLink>
                  )}
                </div>
                <Badge variant={variant}>{label}</Badge>
              </li>
            );
          })}
        </LineList>
      )}
      <ModalFooter>
        <ModalCancel>Close</ModalCancel>
      </ModalFooter>
    </div>
  );
}
