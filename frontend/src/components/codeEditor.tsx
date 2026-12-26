'use client';

import dynamic from 'next/dynamic';
import type { ReactNode } from 'react';

import { Skeleton } from '@/components/ui/skeleton';

export type CodeSyntax = 'python' | 'javascript' | 'typescript' | 'java' | 'cpp' | 'css' | 'html' | 'json' | 'text';

export type CodeEditorProps = {
  /** Names the editor for screen readers. */
  label: string;
  value: string;
  onChange: (value: string) => void;
  syntax: CodeSyntax;
  maxLength?: number;
  isReadOnly?: boolean;
  /** Copy, cut, paste and drop do nothing. The events still reach the page, which can note them. */
  isClipboardOff?: boolean;
  /** Ctrl + Enter, or Cmd + Enter on a Mac. */
  onRun?: () => void;
  /** The bar above the code. It is dark: see `EditorButton`. */
  toolbar?: ReactNode;
  className?: string;
};

/**
 * CodeMirror in the colours of the design. It only edits text: the backend runs the code. Give it another `key` for
 * another file, so that "undo" never brings back the text of the file before. Loaded when it is first shown.
 */
export const CodeEditor = dynamic<CodeEditorProps>(
  () => import('./codeEditorView').then(({ CodeEditorView }) => CodeEditorView),
  { ssr: false, loading: () => <Skeleton className="min-h-96 rounded-xl motion-reduce:animate-none" /> },
);
