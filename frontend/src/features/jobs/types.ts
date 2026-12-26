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
  /** Its setup is finalised and it is not closed, so campaigns can use it. */
  is_ready: boolean;
  /** ISO time */
  created_at: string;
};

/** `GET /jobs/{job_id}`, and the answer of `POST /jobs`. */
export type Job = JobListItem & {
  description: string;
  industry: string;
  /** What a person must have. AI makes these must-have skills. */
  requirements: string[];
  skills: JobSkill[];
  campaign_count: number;
  /**
   * False once someone has applied or was invited: description, requirements, industry, department, employment type and experience can no longer change.
   */
  can_edit_details: boolean;
  /** The hidden campaign with its skills, rounds and questions. Null until the setup was started. */
  setup_campaign_id: string | null;
  finalised_at: string | null;
};

export type JobList = { items: JobListItem[]; total: number; page: number; page_size: number };

export type JobListQuery = { search?: string; status?: JobStatus; page?: number; page_size?: number };

export type JobCreateInput = {
  title: string;
  description?: string;
  industry?: string;
  requirements?: string[];
  department?: string;
  employment_type?: EmploymentType;
  experience_min?: number;
  experience_max?: number;
  openings?: number;
  /** The form only offers "Closed" while editing, so a new opening is never created already closed. */
  status?: 'draft' | 'active';
};

/**
 * Only the changed fields. `title`, `description`, `industry`, `requirements`, `department`, `openings`
 * and `status` cannot be sent as `null`. `employment_type`, `experience_min` and `experience_max` can be sent as
 * `null` to clear them.
 */
export type JobUpdatePatch = Partial<{
  title: string;
  description: string;
  industry: string;
  requirements: string[];
  department: string;
  employment_type: EmploymentType | null;
  experience_min: number | null;
  experience_max: number | null;
  openings: number;
  status: JobStatus;
}>;
