import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type { ProjectRun, WorkFile, WorkSave, WorkTask } from '../types';

type Options = { signal?: AbortSignal };
export type ProjectRunKind = 'tests' | 'preview';

const { CANDIDATE } = urls;

/** A work task of the candidate, with or without a project. Start and submit are in `attemptService`. */
export const workTaskService = {
  get: (id: string, options?: Options) => api.get<WorkTask>(CANDIDATE.ATTEMPT_PART(id, 'work-task'), options),
  /** Replaces everything that was written. Files have their own calls. */
  save: (id: string, work: WorkSave) => api.put<{ saved_at: string }>(CANDIDATE.ATTEMPT_PART(id, 'work-task'), work),

  addFile: (id: string, file: File) => {
    const form = new FormData();
    form.set('file', file);
    return api.post<WorkFile>(CANDIDATE.ATTEMPT_PART(id, 'work-files'), form);
  },
  removeFile: (id: string, fileId: string) => api.delete<unknown>(CANDIDATE.WORK_FILE(id, fileId)),
  /** For a file from the company. The link works for 5 minutes. */
  attachmentLink: (id: string, fileId: string) =>
    api.get<{ url: string; expires_at: string }>(CANDIDATE.ATTACHMENT_LINK(id, fileId)),

  /** Both use what is saved, not what is on the screen. */
  startRun: (id: string, kind: ProjectRunKind) => api.post<ProjectRun>(CANDIDATE.ATTEMPT_PART(id, `project/${kind}`)),
  run: (id: string, runId: string) => api.get<ProjectRun>(CANDIDATE.PROJECT_RUN(id, runId)),
};
