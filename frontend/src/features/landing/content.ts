export const NAV_LINKS = [
  { href: '#how', label: 'How it works' },
  { href: '#ask', label: 'The interviewers' },
  { href: '#report', label: 'The report' },
  { href: '#plans', label: 'Plans' },
  { href: '#faq', label: 'Questions' },
] as const;

export const INTERVIEWERS = [
  { id: 'anaya', name: 'Anaya', role: 'HR interviewer', intro: 'Anaya, HR interviewer,' },
  { id: 'kabir', name: 'Kabir', role: 'Field expert', intro: 'Kabir, field expert,' },
  { id: 'ritu', name: 'Ritu', role: 'Management', intro: 'Ritu, management,' },
] as const;

export type InterviewerId = (typeof INTERVIEWERS)[number]['id'];

export const FIELDS = [
  {
    id: 'it',
    name: 'IT',
    questions: {
      anaya: 'Tell us about a bug you fixed under pressure.',
      kabir: 'A payment request is sent twice. How do you stop a double charge?',
      ritu: 'A release is late and a client is waiting. What do you tell them first?',
    },
  },
  {
    id: 'management',
    name: 'Management',
    questions: {
      anaya: 'How do you give feedback to someone senior to you?',
      kabir: 'Two teams need the same person this week. How do you choose?',
      ritu: 'Your project will miss its budget. When do you raise it, and how?',
    },
  },
  {
    id: 'law',
    name: 'Law',
    questions: {
      anaya: 'How do you stay calm with a difficult client?',
      kabir: 'A contract has no exit clause. What do you advise first?',
      ritu: 'A partner disagrees with your view. How do you make your case?',
    },
  },
  {
    id: 'commerce',
    name: 'Commerce',
    questions: {
      anaya: 'Tell us about a time you found your own mistake.',
      kabir: 'The bank balance and the books do not match. Where do you start?',
      ritu: 'A manager wants a payment made without a bill. What do you do?',
    },
  },
  {
    id: 'marketing',
    name: 'Marketing and sales',
    questions: {
      anaya: 'How do you handle hearing no all day?',
      kabir: 'A buyer says the price is too high. What do you ask next?',
      ritu: 'You can keep only one campaign. How do you pick it?',
    },
  },
  {
    id: 'design',
    name: 'Design',
    questions: {
      anaya: 'Tell us about feedback that changed your work.',
      kabir: 'Users miss the main button. How do you find out why?',
      ritu: 'The deadline moved up a week. What do you leave out?',
    },
  },
  {
    id: 'engineering',
    name: 'Engineering',
    questions: {
      anaya: 'How do you explain a technical risk to a non-engineer?',
      kabir: 'A part fails after 200 hours of use. How do you find the cause?',
      ritu: 'Safety checks will delay the handover. What do you decide?',
    },
  },
  {
    id: 'education',
    name: 'Education',
    questions: {
      anaya: 'What do you do when a class loses interest?',
      kabir: 'Half the class fails a test. What do you change next?',
      ritu: 'A parent disagrees with a grade. How do you respond?',
    },
  },
  {
    id: 'healthcare',
    name: 'Healthcare',
    questions: {
      anaya: 'How do you look after yourself on a long shift?',
      kabir: 'Two patients need help at once. How do you decide who is first?',
      ritu: 'You notice a colleague skip a safety step. What do you do?',
    },
  },
] as const satisfies readonly { id: string; name: string; questions: Record<InterviewerId, string> }[];

export type FieldId = (typeof FIELDS)[number]['id'];

/** From the design. The API has no plans yet: read them from it once it does. Smallest first. */
export const PLANS = [
  { name: 'Starter', price: 6000, interviews: 50, validDays: 30, className: 'bg-secondary' },
  { name: 'Growth', price: 18000, interviews: 200, validDays: 30, className: 'bg-sun-soft' },
  { name: 'Scale', price: 45000, interviews: 600, validDays: 30, className: 'bg-coral-soft' },
] as const;

export const FAQS = [
  {
    question: 'Does the AI decide who gets hired?',
    answer:
      'No. The AI asks, listens and scores, and gives a reason for each score. Only a person on your team can shortlist, hold or reject a candidate.',
  },
  {
    question: 'Do candidates need an account?',
    answer:
      'No. They open the link in their invite, read that AI runs the interview, agree, check the microphone and start.',
  },
  {
    question: 'What if the microphone stops working?',
    answer: 'They can type their answers instead and carry on.',
  },
  {
    question: 'Which jobs can we use it for?',
    answer:
      'Jobs in nine fields: IT, management, law, commerce, marketing and sales, design, engineering, education and healthcare. Questions come from your job description and the candidate’s resume.',
  },
  {
    question: 'How do credits work?',
    answer:
      '1 credit is 1 interview. It is used when the candidate starts, so adding candidates and sending invites costs nothing. Credits are valid for 30 days.',
  },
  {
    question: 'How do we get started?',
    answer: 'Register your organisation. We review every request before the first log in.',
  },
] as const;
