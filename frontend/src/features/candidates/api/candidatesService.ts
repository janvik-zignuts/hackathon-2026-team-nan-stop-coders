import {
  DEMO_CANDIDATE_TOTAL,
  DEMO_CANDIDATES,
  DEMO_IMPORT_ROWS,
  DEMO_INVITE,
  DEMO_OPEN_JOBS,
  DEMO_RESUME,
  DEMO_SCREEN_SETUP,
} from '@/constants/demo/candidates';
import { DEMO_ORGANISATION } from '@/constants/demo/organisation';
import { ApiError } from '@/lib/api/errors';
import { demoResponse } from '@/lib/demo/demoResponse';

import { getMatch, splitSkills } from '../match';
import type { CandidateInput } from '../schema';
import type { CandidateFilters } from '../searchParams';
import type {
  Candidate,
  CandidateList,
  ImportFile,
  ImportRow,
  InterviewMode,
  InviteSetup,
  OpenJob,
  ResumeResult,
  ScreenSetup,
  SkillMatch,
} from '../types';

type RequestOptions = { signal?: AbortSignal };

export type SendInviteVariables = { id: string; templateId: string; mode: InterviewMode };

// Demo data until the API is ready. Changes last until the page is reloaded.
let candidates = DEMO_CANDIDATES;
/** Candidates whose third computer is connected. */
const connected = new Set<string>();

const creditsLeft = DEMO_ORGANISATION.credits.total - DEMO_ORGANISATION.credits.used;
const isSameEmail = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();

function find(id: string): Candidate {
  const candidate = candidates.find((item) => item.id === id);
  if (!candidate) throw new ApiError(404, 'This candidate was not found.');
  return candidate;
}

function update(id: string, patch: Partial<Candidate>): Candidate {
  const candidate = { ...find(id), ...patch };
  candidates = candidates.map((item) => (item.id === id ? candidate : item));
  return candidate;
}

function createId(name: string): string {
  const slug =
    name
      .trim()
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-|-$/g, '') || 'candidate';
  let id = slug;
  for (let copy = 2; id === 'new' || candidates.some((item) => item.id === id); copy += 1) id = `${slug}-${copy}`;
  return id;
}

function assertNewEmail(email: string, ownId?: string) {
  if (candidates.some((item) => item.id !== ownId && isSameEmail(item.email, email))) {
    throw new ApiError(422, 'Please check the highlighted fields.', {
      email: 'A candidate with this email is already added.',
    });
  }
}

function matchWithJob(job: string, skills: Candidate['skills'], known: readonly SkillMatch[], otherwise: string) {
  const { items, percent } = getMatch(DEMO_OPEN_JOBS.find(({ title }) => title === job)?.skills ?? [], skills);
  return {
    matchPercent: percent,
    skillMatches: items.map(({ name, skill }): SkillMatch => {
      if (!skill) return { skill: name, isFound: false, evidence: 'Not mentioned. Kabir will ask about it' };
      const before = known.find((item) => item.isFound && item.skill === name);
      return {
        skill: name,
        isFound: true,
        evidence: before?.evidence ?? (skill.isFromResume ? 'Listed in the resume' : otherwise),
      };
    }),
  };
}

const newCandidate = { score: null, status: 'added', addedBy: 'Meera Joshi' } as const;

export const candidatesService = {
  list: ({ q, status }: CandidateFilters, options?: RequestOptions): Promise<CandidateList> => {
    const search = q.trim().toLowerCase();
    return demoResponse(
      {
        items: candidates.filter(
          (item) =>
            (status === 'all' || item.status === status) && `${item.name} ${item.job}`.toLowerCase().includes(search),
        ),
        recentCount: candidates.length,
        total: DEMO_CANDIDATE_TOTAL + candidates.length - DEMO_CANDIDATES.length,
        openJobCount: DEMO_OPEN_JOBS.length,
      },
      options,
    );
  },

  detail: async (id: string, options?: RequestOptions): Promise<Candidate> => demoResponse(find(id), options),

  openJobs: (options?: RequestOptions): Promise<OpenJob[]> => demoResponse(DEMO_OPEN_JOBS, options),

  /** The demo does not open the file: it always finds the same person. */
  readResume: (file: File): Promise<ResumeResult> =>
    demoResponse({ ...DEMO_RESUME, fileName: file.name }, { delayMs: 1400 }),

  create: async (input: CandidateInput): Promise<Candidate> => {
    assertNewEmail(input.email);
    const candidate: Candidate = {
      ...input,
      ...newCandidate,
      ...matchWithJob(input.job, input.skills, [], 'Added by your team'),
      id: createId(input.name),
      addedAt: new Date().toISOString(),
    };
    candidates = [candidate, ...candidates];
    return demoResponse(candidate);
  },

  update: async (id: string, input: CandidateInput): Promise<Candidate> => {
    assertNewEmail(input.email, id);
    const { skillMatches } = find(id);
    return demoResponse(
      update(id, { ...input, ...matchWithJob(input.job, input.skills, skillMatches, 'Added by your team') }),
    );
  },

  /** The demo does not open the file: it always finds the same rows. */
  readImportFile: (file: File): Promise<ImportFile> =>
    demoResponse(
      {
        fileName: file.name,
        rows: DEMO_IMPORT_ROWS,
        existingEmails: candidates.map(({ email }) => email.toLowerCase()),
      },
      { delayMs: 1200 },
    ),

  importRows: (rows: ImportRow[]): Promise<{ savedCount: number }> => {
    const added: Candidate[] = [];
    for (const row of rows) {
      const skills = splitSkills(row.skills).map((name) => ({ name, isFromResume: false }));
      let id = createId(row.name);
      while (added.some((item) => item.id === id)) id = `${id}-2`;
      added.push({
        ...row,
        ...newCandidate,
        ...matchWithJob(row.job, skills, [], 'Listed in the imported file'),
        id,
        name: row.name.trim(),
        email: row.email.trim(),
        skills,
        source: '',
        linkedin: '',
        site: '',
        note: '',
        resumeFile: null,
        resumeDetails: null,
        addedAt: new Date().toISOString(),
      });
    }
    candidates = [...added, ...candidates];
    return demoResponse({ savedCount: added.length });
  },

  inviteSetup: async (id: string, options?: RequestOptions): Promise<InviteSetup> => {
    const { name, job } = find(id);
    const { templates, worksUntil } = DEMO_INVITE;
    return demoResponse(
      {
        link: `verviq.example/i/${name.split(' ')[0].toLowerCase()}-7k2m`,
        worksUntil,
        templates: templates.map(({ id: templateId, label }) => ({ id: templateId, label })),
        suggestedTemplateId: (templates.find((template) => template.job === job) ?? templates[0]).id,
        creditsLeft,
      },
      options,
    );
  },

  /** An invite does not move back someone who has already started. */
  sendInvite: async ({ id }: SendInviteVariables): Promise<Candidate> => {
    const { status } = find(id);
    return demoResponse(update(id, { status: status === 'added' ? 'invited' : status }));
  },

  screenSetup: async (id: string, options?: RequestOptions): Promise<ScreenSetup> => {
    find(id);
    const { stations, ...setup } = DEMO_SCREEN_SETUP;
    return demoResponse(
      {
        ...setup,
        creditsLeft,
        stations: stations.map((station) =>
          station.isReady || !connected.has(id) ? station : { ...station, isReady: true, detail: 'Sound works' },
        ),
      },
      options,
    );
  },

  /** The demo connects the last computer on the first check. */
  checkScreens: async (id: string): Promise<ScreenSetup> => {
    connected.add(id);
    return candidatesService.screenSetup(id);
  },

  startInterview: async (id: string): Promise<Candidate> => demoResponse(update(id, { status: 'in_progress' })),
};
