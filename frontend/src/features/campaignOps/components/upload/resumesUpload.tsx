'use client';

import { useId, useState } from 'react';

import { FileDrop } from '@/components/fileDrop';
import { Panel } from '@/components/panel';
import { TextLink } from '@/components/textLink';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { plural } from '@/lib/plural';

import { useUploadResumes } from '../../api/hooks/useUploadResumes';
import { errorText } from '../../display';
import type { ResumeUploadResult } from '../../types';

const MAX_BYTES = 5 * 1024 * 1024;
/** The server takes 20 at once. Smaller groups keep one slow connection from losing all of them. */
const GROUP = 5;

type FileResult = ResumeUploadResult['files'][number];
const STATUS = {
  saved: { label: 'Saved', variant: 'success' },
  no_match: { label: 'Nobody has this email', variant: 'warning' },
  refused: { label: 'Not saved', variant: 'destructive' },
} as const;

/** What the server would refuse anyway, said before the upload. */
function localProblem(file: File): string | null {
  if (!/\.(pdf|docx)$/i.test(file.name)) return 'Use a PDF or DOCX file.';
  if (file.size > MAX_BYTES) return 'The file is larger than 5 MB.';
  return null;
}

/** A file belongs to the person whose email is its name. */
export function ResumesUpload({ campaignId }: { campaignId: string }) {
  const id = useId();
  const upload = useUploadResumes(campaignId);
  const [files, setFiles] = useState<File[]>([]);
  const [results, setResults] = useState<FileResult[]>([]);
  const [isSending, setIsSending] = useState(false);

  /** A file with the same name replaces the older one. */
  const addFiles = (added: File[]) =>
    setFiles((current) => [...new Map([...current, ...added].map((file) => [file.name, file])).values()]);

  const send = async () => {
    setIsSending(true);
    const refused = files.flatMap((file): FileResult[] => {
      const reason = localProblem(file);
      return reason ? [{ filename: file.name, status: 'refused', reason, application_id: null }] : [];
    });
    setResults(refused);
    const good = files.filter((file) => !localProblem(file));
    for (let start = 0; start < good.length; start += GROUP) {
      const group = good.slice(start, start + GROUP);
      try {
        const answer = await upload.mutateAsync(group);
        setResults((current) => [...current, ...answer.files]);
      } catch (error) {
        const reason = errorText(error);
        setResults((current) => [
          ...current,
          ...group.map((file): FileResult => ({
            filename: file.name,
            status: 'refused',
            reason,
            application_id: null,
          })),
        ]);
      }
    }
    setFiles([]);
    setIsSending(false);
  };

  return (
    <Panel aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>2. Their resumes</h2>
      <p>
        Name each file after the person&apos;s email, such as <strong>meera@mail.example.pdf</strong>. A new file
        replaces an older one.
      </p>
      <FileDrop
        title={files.length ? `${plural(files.length, 'file')} chosen` : 'Add resumes'}
        description="PDF or DOCX, up to 5 MB each."
        accept=".pdf,.docx"
        buttonLabel={files.length ? 'Add more files' : 'Choose files'}
        isBusy={isSending}
        onFiles={addFiles}
        actions={
          files.length > 0 && (
            <>
              <Button type="button" disabled={isSending} onClick={() => void send()}>
                {isSending ? 'Uploading…' : `Upload ${plural(files.length, 'file')}`}
              </Button>
              <Button type="button" variant="ghost" disabled={isSending} onClick={() => setFiles([])}>
                Remove all
              </Button>
            </>
          )
        }
      />
      {files.length > 0 && (
        <ul className="list-disc pl-5">
          {files.map((file) => (
            <li key={file.name} className="wrap-break-word">
              {file.name}
              {localProblem(file) && <strong>. {localProblem(file)}</strong>}
            </li>
          ))}
        </ul>
      )}
      {results.length > 0 && (
        <div className="flex flex-col gap-3 border-t pt-4">
          <p role="status">
            {results.filter(({ status }) => status === 'saved').length} of {results.length} saved.
          </p>
          <ul className="flex flex-col gap-2">
            {results.map((result, index) => (
              <li
                key={`${result.filename}-${index}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3"
              >
                <span className="min-w-0">
                  <span className="wrap-break-word">{result.filename}</span>
                  {result.reason && <span className="block text-muted-foreground">{result.reason}</span>}
                  {result.application_id && (
                    <TextLink
                      className="block py-0"
                      href={`/campaigns/${campaignId}/candidates/${result.application_id}`}
                    >
                      Open profile
                    </TextLink>
                  )}
                </span>
                <Badge variant={STATUS[result.status].variant}>{STATUS[result.status].label}</Badge>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Panel>
  );
}
