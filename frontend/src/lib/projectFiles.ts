import * as z from 'zod';

import type { CodeSyntax } from '@/components/codeEditor';

export type ProjectFile = { path: string; content: string };

// The limits are the backend's own: projects/constants.py and projects/schemas.py.
export const MAX_PROJECT_FILES = 40;
export const MAX_FILE_LENGTH = 50_000;
export const MAX_PROJECT_LENGTH = 300_000;
export const MAX_PATH_LENGTH = 200;
export const MAX_HIDDEN_FILES = 10;

/** Folders and names without spaces. No part starts with a dot. */
const PATH = /^[\w-][\w.-]*(\/[\w-][\w.-]*)*$/;

const NODE_FILES = /(^|\/)(package(-lock)?\.json|vite(st)?\.(config|setup|workspace)\.[^/]+|node_modules)(\/|$)/;
/** Files that belong to a kit, so nobody can replace them. */
const LOCKED: Record<string, RegExp[]> = {
  frontend: [NODE_FILES],
  node: [/^server\.js$/, NODE_FILES],
  python: [/(^|\/)(pytest\.ini|requirements\.txt|pyproject\.toml|tox\.ini|setup\.cfg|sitecustomize\.py|pytest\.py)$/],
};

const NODE_TESTS = /(^|\/)[^/]+\.(test|spec)\.[cm]?[jt]sx?$/;
/** The files that a kit runs as tests. */
const TEST_FILES: Record<string, RegExp> = {
  frontend: NODE_TESTS,
  node: NODE_TESTS,
  python: /(^|\/)(test_[^/]+|[^/]+_test|conftest)\.py$/,
};
/** True for a kit that is not known here: the backend checks it anyway. */
export const isTestFile = (path: string, kit: string) => TEST_FILES[kit]?.test(path) ?? true;

/** What is wrong with the name of a new file, or null. */
export function pathProblem(path: string, files: readonly ProjectFile[], kit: string): string | null {
  if (path.length > MAX_PATH_LENGTH) return `Use ${MAX_PATH_LENGTH} characters or fewer.`;
  if (!PATH.test(path)) return 'Use a file name like src/App.jsx, without spaces.';
  // `App.jsx` and `app.jsx` are the same file on many computers.
  if (files.some((file) => file.path.toLowerCase() === path.toLowerCase())) return 'Two files have the same name.';
  if (LOCKED[kit]?.some((pattern) => pattern.test(path))) return `${path} belongs to the kit and cannot be changed.`;
  return null;
}

/** The name of a new file, which has to fit the files that are there. */
export const newFileSchema = (files: readonly ProjectFile[], kit: string) =>
  z.object({
    path: z
      .string()
      .trim()
      .superRefine((path, context) => {
        const message = pathProblem(path, files, kit);
        if (message) context.addIssue({ code: 'custom', message });
      }),
  });
export type NewFileInput = z.infer<ReturnType<typeof newFileSchema>>;

const SYNTAXES: Record<string, CodeSyntax> = {
  js: 'javascript',
  jsx: 'javascript',
  mjs: 'javascript',
  cjs: 'javascript',
  ts: 'typescript',
  tsx: 'typescript',
  py: 'python',
  java: 'java',
  cpp: 'cpp',
  css: 'css',
  html: 'html',
  json: 'json',
};
export const syntaxOf = (path: string): CodeSyntax => SYNTAXES[path.split('.').pop()?.toLowerCase() ?? ''] ?? 'text';
