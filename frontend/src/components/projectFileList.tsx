'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FileCode2Icon, PlusIcon, Trash2Icon } from 'lucide-react';
import { useId, useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { TextField } from '@/components/form/textField';
import { Button } from '@/components/ui/button';
import { MAX_PROJECT_FILES, newFileSchema, type NewFileInput, type ProjectFile } from '@/lib/projectFiles';
import { cn } from '@/lib/utils';

type ProjectFileListProps = {
  files: readonly ProjectFile[];
  currentPath: string;
  /** Decides which file names are taken by the kit. */
  kit: string;
  isLocked: boolean;
  maxFiles?: number;
  /** The level that fits the headings around it. */
  headingAs?: 'h2' | 'h5';
  onOpen: (path: string) => void;
  onAdd: (path: string) => void;
  onRemove: (path: string) => void;
  className?: string;
};

/** The files of a project: open, add and delete. */
export function ProjectFileList({
  files,
  currentPath,
  kit,
  isLocked,
  maxFiles = MAX_PROJECT_FILES,
  headingAs: Heading = 'h2',
  onOpen,
  onAdd,
  onRemove,
  className,
}: ProjectFileListProps) {
  const id = useId();
  const [isAdding, setIsAdding] = useState(false);
  const [removing, setRemoving] = useState<string | null>(null);

  return (
    <section aria-labelledby={id} className={cn('flex min-w-0 flex-col gap-3', className)}>
      <Heading id={id}>Files</Heading>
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
          disabled={isLocked || files.length >= maxFiles}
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

  const add = () => void form.handleSubmit(({ path }) => onAdd(path))();

  return (
    <FormProvider {...form}>
      {/* Not a form element: the list can be inside another form, and forms cannot be nested. */}
      <div
        role="group"
        aria-label="New file"
        className="flex flex-col gap-3"
        onKeyDown={(event) => {
          if (event.key !== 'Enter' || !(event.target instanceof HTMLInputElement)) return;
          event.preventDefault();
          add();
        }}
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
          <Button type="button" disabled={isLocked} onClick={add}>
            Add
          </Button>
          <Button type="button" variant="outline" onMouseDown={(event) => event.preventDefault()} onClick={onCancel}>
            Cancel
          </Button>
        </div>
      </div>
    </FormProvider>
  );
}
