'use client';

import { DownloadIcon } from 'lucide-react';
import { useState } from 'react';

import { FileDrop } from '@/components/fileDrop';
import { Modal } from '@/components/modal';
import { Button } from '@/components/ui/button';

import { useReadImportFile } from '../api/hooks/useReadImportFile';
import { downloadSampleFile } from '../downloadSampleFile';
import type { ImportFile, JobOption } from '../types';

const MAX_FILE_BYTES = 10 * 1024 * 1024;
const FILE_TYPES = /\.(csv|xlsx)$/i;

type ImportFileDialogProps = {
  open: boolean;
  /** The open positions, for the sample file. `undefined` while loading. */
  jobs: JobOption[] | undefined;
  onClose: () => void;
  onRead: (file: ImportFile) => void;
};

export function ImportFileDialog({ open, jobs, onClose, onRead }: ImportFileDialogProps) {
  const readFile = useReadImportFile();
  const [typeError, setTypeError] = useState('');
  const error = typeError || readFile.error?.message;

  const close = () => {
    // Forgets the file being read, so its answer does not open the review after closing.
    readFile.reset();
    setTypeError('');
    onClose();
  };

  const read = (file: File) => {
    if (!FILE_TYPES.test(file.name) || file.size > MAX_FILE_BYTES) {
      setTypeError('Choose a CSV or XLSX file of up to 10 MB.');
      return;
    }
    setTypeError('');
    readFile.mutate(file, { onSuccess: onRead });
  };

  return (
    <Modal
      open={open}
      onOpenChange={(isOpen) => !isOpen && close()}
      title="Import candidates"
      description="Use one row for each candidate. You check everything in a table before it is saved."
      size="lg"
    >
      <div className="flex flex-col gap-4">
        <FileDrop
          title={readFile.isPending ? readFile.variables.name : 'Upload a CSV or Excel file'}
          description={
            readFile.isPending ? 'Reading the file…' : 'CSV or XLSX, up to 10 MB. Only the first sheet is read.'
          }
          accept=".csv,.xlsx"
          buttonLabel="Choose file"
          isBusy={readFile.isPending}
          onFile={read}
        />
        {error && (
          <p role="alert" className="text-destructive">
            {error}
          </p>
        )}
        <div className="flex flex-col gap-2">
          <h3>New to this? Start with the sample file</h3>
          <p>
            <strong>Needed columns:</strong> name, email and position. <strong>Optional:</strong> phone, city,
            experience, current role, current company, can start in, skills.
          </p>
          <p>
            {jobs?.length === 0
              ? 'No position is open yet, so the sample cannot be saved. Open a position first.'
              : 'The sample has three made-up candidates for your open positions. You can import it as it is.'}
          </p>
          <Button
            type="button"
            variant="outline"
            className="self-start"
            disabled={!jobs}
            onClick={() => jobs && downloadSampleFile(jobs)}
          >
            <DownloadIcon aria-hidden />
            Download sample file
          </Button>
        </div>
      </div>
    </Modal>
  );
}
