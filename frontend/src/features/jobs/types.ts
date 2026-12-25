export type JobStatus = 'draft' | 'active' | 'closed';
export type EmploymentType = 'full_time' | 'part_time' | 'contract' | 'internship';
export type SkillNeed = 'required' | 'preferred';

export type JobSkill = { id?: string; name: string; need: SkillNeed };

/**
 * Shown to users as an "opening". The backend calls it a job.
 * Fields on both the list and the detail view.
 */
export type JobListItem = {
  id: string;
  title: string;
  department: string | null;
  employment_type: EmploymentType | null;
  experience_min: number | null;
  experience_max: number | null;
  openings: number;
  status: JobStatus;
  skill_count: number;
  active_applications: number;
  /** ISO time */
  created_at: string;
};

/** `GET /jobs/{job_id}`, and the answer of `POST /jobs`. */
export type Job = JobListItem & {
  description: string;
  skills: JobSkill[];
  campaign_count: number;
  /**
   * False once a campaign uses this job, or someone has applied to it: title, description,
   * department, employment type and experience can no longer change.
   */
  can_edit_details: boolean;
};

export type JobList = { items: JobListItem[]; total: number; page: number; page_size: number };

export type JobListQuery = { search?: string; status?: JobStatus; page?: number; page_size?: number };

export type JobCreateInput = {
  title: string;
  description?: string;
  department?: string;
  employment_type?: EmploymentType;
  experience_min?: number;
  experience_max?: number;
  openings?: number;
  /** The form only offers "Closed" while editing, so a new opening is never created already closed. */
  status?: 'draft' | 'active';
  skills: { name: string; need?: SkillNeed }[];
};

/**
 * Only the changed fields. `title`, `description`, `department`, `openings`, `status` and `skills`
 * cannot be sent as `null`. `employment_type`, `experience_min` and `experience_max` can be sent as
 * `null` to clear them.
 */
export type JobUpdatePatch = Partial<{
  title: string;
  description: string;
  department: string;
  employment_type: EmploymentType | null;
  experience_min: number | null;
  experience_max: number | null;
  openings: number;
  status: JobStatus;
  skills: { name: string; need?: SkillNeed }[];
}>;
