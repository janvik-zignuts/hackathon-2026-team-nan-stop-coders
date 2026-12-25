export type FormField = 'degree' | 'graduation_year' | 'marks_percent' | 'experience_years' | 'location';
export type StepKind = 'test' | 'interview';
export type Notice = { title: string; version: number; sections: { heading: string; items: string[] }[] };

export type PublicJob = {
  job_id: string;
  title: string;
  description: string;
  department: string;
  employment_type: 'full_time' | 'part_time' | 'contract' | 'internship' | null;
  experience_min: number | null;
  experience_max: number | null;
  openings: number;
  steps: { kind: StepKind; minutes: number }[];
  data_notice: Notice;
};

export type PublicCampaign = {
  state: 'open' | 'not_open' | 'paused' | 'closed';
  name: string;
  organisation_name: string;
  opens_on: string | null;
  closes_on: string | null;
  time_zone: string;
  details: { description: string; jobs: PublicJob[]; fields: FormField[] } | null;
};

export type ApplyResult = { status: 'created' | 'check_email'; resume_saved: boolean | null };

export type CandidatePage = {
  organisation_name: string;
  job_name: string;
  campaign_name: string;
  first_name: string;
  must_accept_data_notice: boolean;
  data_notice: Notice | null;
  next_step: {
    code: string;
    heading: string;
    text: string;
    button: string | null;
    opens_at: string | null;
    closes_at: string | null;
    meeting_url: string | null;
    can_ask_for_time: boolean;
    time_requested: boolean;
  };
  progress: { step_id: string; kind: StepKind; minutes: number; state: 'waiting' | 'open' | 'in_progress' | 'done' }[];
  deletion_requested: boolean;
};
