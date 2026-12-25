'use client';

import { FileTextIcon } from 'lucide-react';
import { useEffect, useState } from 'react';

import { Modal } from '@/components/modal';
import { PdfViewer } from '@/components/pdfViewer';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useResumePdf } from '../api/hooks/useResumePdf';

type OpenResumeButtonProps = { applicationId: string; name: string; filename: string };

export function OpenResumeButton({ applicationId, name, filename }: OpenResumeButtonProps) {
  const resumePdf = useResumePdf();
  const [url, setUrl] = useState('');
  // Frees the file when the pop-up closes or the page is left.
  useEffect(() => () => URL.revokeObjectURL(url), [url]);

  const open = () => {
    // Every request is recorded as someone opening the file, so none is sent for a file that cannot be shown.
    if (/\.docx$/i.test(filename)) {
      notify.warning('Browsers cannot show Word files, so this resume cannot be viewed here.');
      return;
    }
    resumePdf.mutate(applicationId, {
      onSuccess: (pdf) => {
        if (pdf) setUrl(URL.createObjectURL(pdf));
        else notify.warning('This resume cannot be shown here.');
      },
      onError: ({ message }) => notify.danger(message),
    });
  };

  return (
    <>
      <Button
        type="button"
        variant="outline"
        className="self-start"
        disabled={resumePdf.isPending}
        aria-busy={resumePdf.isPending}
        onClick={open}
      >
        <FileTextIcon aria-hidden />
        {resumePdf.isPending ? 'Opening…' : 'Open resume'}
      </Button>
      <Modal open={!!url} onOpenChange={() => setUrl('')} title={`Resume of ${name}`} size="xl">
        {url && <PdfViewer url={url} title={`Resume of ${name}`} className="h-[70dvh]" />}
      </Modal>
    </>
  );
}
