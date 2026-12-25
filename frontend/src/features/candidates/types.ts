import type { IllustrationName } from '@/components/illustration';
import type { CandidateStatus } from '@/lib/candidateStatus';

export type CandidateSkill = {
  name: string;
  /** False when a person added it. */
  isFromResume: boolean;
};

/** The details that reading a resume can fill in. */
export type ResumeDetails = {
  name: string;
  email: string;
  phone: string;
  city: string;
  experience: string;
  role: string;
  company: string;
};

export type ResumeResult = { fileName: string; details: ResumeDetails; skills: string[] };

/** One skill the job needs, and what the resume says about it. */
export type SkillMatch = { skill: string; isFound: boolean; evidence: string };

/** Empty text means the detail is not known. */
export type Candidate = ResumeDetails & {
  id: string;
  /** Title of the job they apply for. */
  job: string;
  notice: string;
  source: string;
  linkedin: string;
  site: string;
  note: string;
  resumeFile: string | null;
  /** What the resume said, to mark the details that still match it. */
  resumeDetails: ResumeDetails | null;
  skills: CandidateSkill[];
  /** 0 to 100 */
  matchPercent: number;
  skillMatches: SkillMatch[];
  /** Out of 100. null until the interview is scored. */
  score: number | null;
  status: CandidateStatus;
  /** ISO time */
  addedAt: string;
  addedBy: string;
};

export type CandidateList = {
  items: Candidate[];
  /** How many recent candidates the search and the status choose from. */
  recentCount: number;
  /** Everyone in the organisation. */
  total: number;
  openJobCount: number;
};

/** A job that takes candidates, with the skills it needs. */
export type OpenJob = { title: string; skills: string[] };

/** One row of an imported file. Every value is text, and may be empty or wrong. */
export type ImportRow = {
  key: number;
  name: string;
  email: string;
  phone: string;
  city: string;
  job: string;
  experience: string;
  role: string;
  company: string;
  notice: string;
  /** With commas between them. */
  skills: string;
};

export type ImportFile = {
  fileName: string;
  rows: ImportRow[];
  /** Lower case. A row with one of these is already in the list. */
  existingEmails: string[];
};

export type InterviewMode = 'one_screen' | 'three_computers';

export type InviteSetup = {
  link: string;
  /** ISO time */
  worksUntil: string;
  templates: { id: string; label: string }[];
  /** The template made for this candidate's job. */
  suggestedTemplateId: string;
  creditsLeft: number;
};

export type Station = {
  number: number;
  position: string;
  interviewer: string;
  picture: IllustrationName;
  isReady: boolean;
  detail: string;
};

export type ScreenSetup = {
  /** Page to open on each computer. */
  address: string;
  code: string;
  codeMinutes: number;
  creditsLeft: number;
  stations: Station[];
};
