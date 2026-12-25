export const NAV_LINKS = [
  { href: '#how', label: 'How it works' },
  { href: '#fields', label: 'Fields' },
  { href: '#report', label: 'The report' },
  { href: '#plans', label: 'Plans' },
  { href: '#faq', label: 'Questions' },
] as const;

export const INTERVIEWERS = [
  { id: 'anaya', name: 'Anaya', role: 'HR interviewer', intro: 'Anaya, HR interviewer,' },
  { id: 'kabir', name: 'Kabir', role: 'Field expert', intro: 'Kabir, field expert,' },
  { id: 'ritu', name: 'Ritu', role: 'Management', intro: 'Ritu, management,' },
] as const;

type InterviewerId = (typeof INTERVIEWERS)[number]['id'];

export const FIELDS = [
  {
    id: 'it',
    name: 'IT',
    questions: {
      anaya: 'Tell us about a bug you fixed under pressure.',
      kabir: 'A payment request is sent twice. How do you stop a double charge?',
      ritu: 'A release is late and a client is waiting. What do you tell them first?',
    },
    followUps: {
      anaya: 'What did you check first, and why?',
      kabir: 'What if both requests arrive at the same moment?',
      ritu: 'What would you leave out of that message?',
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
    followUps: {
      anaya: 'How did they take it?',
      kabir: 'What would change your choice?',
      ritu: 'What options would you bring with you?',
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
    followUps: {
      anaya: 'Give us an example of what you said.',
      kabir: 'What if the other side refuses to add one?',
      ritu: 'What if they still disagree?',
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
    followUps: {
      anaya: 'What did you change afterwards?',
      kabir: 'What if the difference is very small?',
      ritu: 'What if the manager insists?',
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
    followUps: {
      anaya: 'What keeps you going on a bad week?',
      kabir: 'What if they will not give a reason?',
      ritu: 'Which number would prove you right?',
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
    followUps: {
      anaya: 'What did you do differently next time?',
      kabir: 'What would you test first?',
      ritu: 'How do you explain that cut to the client?',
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
    followUps: {
      anaya: 'How did you know they understood?',
      kabir: 'What if you cannot make it fail again?',
      ritu: 'Who do you tell, and when?',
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
    followUps: {
      anaya: 'How can you tell that it worked?',
      kabir: 'What if the next test goes the same way?',
      ritu: 'What would you show the parent?',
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
    followUps: {
      anaya: 'What do you do when that is not enough?',
      kabir: 'What if their condition changes while you wait?',
      ritu: 'What if they say it is fine?',
    },
  },
] as const satisfies readonly {
  id: string;
  name: string;
  questions: Record<InterviewerId, string>;
  /** Examples of a second question. The real one depends on the candidate's answer. */
  followUps: Record<InterviewerId, string>;
}[];

export type FieldId = (typeof FIELDS)[number]['id'];

/** Examples for each field. A test can have all four kinds of question in any field. */
export const FIELD_EXAMPLES: Record<FieldId, { jobs: string; test: string }> = {
  it: { jobs: 'Developers, testers, support engineers', test: 'Write a short function' },
  management: { jobs: 'Project, product and team managers', test: 'Plan a week with too few people' },
  law: { jobs: 'Associates, contract managers', test: 'Find the risk in a clause' },
  commerce: { jobs: 'Accountants, auditors, bank staff', test: 'Explain a wrong balance' },
  marketing: { jobs: 'Sales, marketing and account teams', test: 'Answer an unhappy buyer' },
  design: { jobs: 'Product, brand and interior designers', test: 'Improve a confusing screen' },
  engineering: { jobs: 'Civil, mechanical, electrical engineers', test: 'Trace the cause of a fault' },
  education: { jobs: 'Teachers, trainers, coordinators', test: 'Plan one lesson' },
  healthcare: { jobs: 'Nurses, care staff, administrators', test: 'Choose what to do first' },
};

export const FAQS = [
  {
    question: 'Does the AI decide who gets hired?',
    answer:
      'No. The AI asks, listens and suggests scores, with a reason for each one. Only a person on your team can move a candidate forward, hold, select or reject them. Your team can also change a mark.',
  },
  {
    question: 'Which jobs can we use it for?',
    answer:
      'Any job you can describe. The skills, test and interview questions start from your own job description, and you can edit all of them. The nine fields on this page are examples.',
  },
  {
    question: 'How do we get started?',
    answer:
      'Register your organisation and choose a plan. We email you a link to set your password. With a paid plan, you pay first and the link comes after the payment is confirmed. Nobody has to approve your registration.',
  },
  {
    question: 'How do credits work?',
    answer:
      '1 credit is 1 candidate’s interview. It is used when the interview starts, so applications, resume matches and online tests cost nothing extra. Coming back after a lost connection, or a second try, does not use another credit.',
  },
  {
    question: 'How long are credits valid?',
    answer:
      'It depends on the plan. Each plan on this page shows how long its credits last. If you buy another plan, the credits add up, and those that end first are used first.',
  },
  {
    question: 'Do candidates need an account?',
    answer:
      'No. They apply through your link, and every email has a personal link to their own page. There they read what is checked and how AI is used, agree, and start.',
  },
  {
    question: 'What if a candidate loses the connection?',
    answer:
      'They open their link again and continue at the same question. If they are away for more than 10 minutes, your team decides: let them continue, end the interview or offer a second try.',
  },
  {
    question: 'Can candidates ask for help or a human interview?',
    answer:
      'Yes. They can ask for extra time, a text-only interview, fewer checks or an interview with a person. Your team reads each request and answers it.',
  },
  {
    question: 'What happens to a candidate’s personal data?',
    answer:
      'It stays inside your organisation. Candidates can ask for deletion at any time from their page. When your team completes the request, their personal details, resume and answers are removed for good.',
  },
] as const;
