'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FileCode2Icon, PlusIcon, Trash2Icon } from 'lucide-react';
import { useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { TextField } from '@/components/form/textField';
import { Button } from '@/components/ui/button';
import { MAX_PROJECT_FILES, type ProjectFile } from '@/lib/projectFiles';
import { cn } from '@/lib/utils';

import { newFileSchema, type NewFileInput } from '../../schema';

type ProjectFileListProps = {
  files: readonly ProjectFile[];
  currentPath: string;
  /** Decides which file names are taken by the kit. */
  kit: string;
  isLocked: boolean;
  onOpen: (path: string) => void;
  onAdd: (path: string) => void;
  onRemove: (path: string) => void;
  className?: string;
};

export function ProjectFileList({
  files,
  currentPath,
  kit,
  isLocked,
  onOpen,
  onAdd,
  onRemove,
  className,
}: ProjectFileListProps) {
  const [isAdding, setIsAdding] = useState(false);
  const [removing, setRemoving] = useState<string | null>(null);

  return (
    <section aria-labelledby="project-files" className={cn('flex min-w-0 flex-col gap-3', className)}>
      <h2 id="project-files">Files</h2>
      <ul className="flex flex-col gap-1">
        {files.map(({ path }) => (
          <li key={path}>
            <button
              type="button"
              aria-current={path === currentPath || undefined}
              onClick={() => onOpen(path)}
              className={cn(
                'flex min-h-11 w-full items-center gap-2 rounded-md px-3 py-1.5 text-left transition-colors',
                path === currentPath ? 'bg-sun-soft font-bold text-sun-foreground' : 'hover:bg-muted',
              )}
            >
              <FileCode2Icon aria-hidden className="size-5 shrink-0" />
              <span className="min-w-0 wrap-anywhere">{path}</span>
            </button>
          </li>
        ))}
      </ul>

      {isAdding ? (
        <NewFileForm
          files={files}
          kit={kit}
          isLocked={isLocked}
          onCancel={() => setIsAdding(false)}
          onAdd={(path) => {
            setIsAdding(false);
            onAdd(path);
          }}
        />
      ) : (
        <Button
          type="button"
          variant="outline"
          disabled={isLocked || files.length >= MAX_PROJECT_FILES}
          onClick={() => setIsAdding(true)}
        >
          <PlusIcon aria-hidden />
          New file
        </Button>
      )}

      {currentPath &&
        (removing === currentPath ? (
          <div role="alert" className="flex flex-col gap-3 rounded-lg bg-sun-soft p-4 text-sun-foreground">
            <strong className="wrap-anywhere">Delete {currentPath}? It cannot be brought back.</strong>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="destructive"
                disabled={isLocked}
                onClick={() => {
                  setRemoving(null);
                  onRemove(currentPath);
                }}
              >
                Delete
              </Button>
              <Button type="button" variant="outline" onClick={() => setRemoving(null)}>
                Keep it
              </Button>
            </div>
          </div>
        ) : (
          <Button type="button" variant="ghost" disabled={isLocked} onClick={() => setRemoving(currentPath)}>
            <Trash2Icon aria-hidden />
            Delete this file
          </Button>
        ))}
    </section>
  );
}

type NewFileFormProps = Pick<ProjectFileListProps, 'files' | 'kit' | 'isLocked' | 'onAdd'> & { onCancel: () => void };

function NewFileForm({ files, kit, isLocked, onAdd, onCancel }: NewFileFormProps) {
  const form = useForm<NewFileInput>({
    resolver: zodResolver(newFileSchema(files, kit)),
    mode: 'all',
    defaultValues: { path: '' },
  });

  return (
    <FormProvider {...form}>
      <form
        method="post"
        noValidate
        className="flex flex-col gap-3"
        onSubmit={form.handleSubmit(({ path }) => onAdd(path))}
      >
        <TextField<NewFileInput>
          name="path"
          label="File name"
          placeholder="src/Button.jsx"
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          autoFocus
        />
        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={isLocked}>
            Add
          </Button>
          <Button type="button" variant="outline" onMouseDown={(event) => event.preventDefault()} onClick={onCancel}>
            Cancel
          </Button>
        </div>
      </form>
    </FormProvider>
  );
}
