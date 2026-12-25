import type { Interviewer, InterviewTemplate, Question, Round, StarterTemplate } from '@/features/templates/types';

const round = (id: string, name: string, description: string, minutes: number, weight: number): Round => ({
  id,
  name,
  description,
  minutes,
  weight,
  isCustom: false,
  hasCodingTest: false,
});

const DEVELOPER_ROUNDS: Round[] = [
  round('interview', 'Interview', 'HR, field expert and management', 30, 50),
  { ...round('practical', 'Practical task', 'Written task or code', 15, 30), hasCodingTest: true },
  round('discussion', 'Group discussion', '3 to 6 people', 15, 20),
];

const DEVELOPER_QUESTIONS: Question[] = [
  {
    id: 'double-charge',
    text: 'A payment request is sent twice by mistake. How do you stop a double charge?',
    interviewer: 'field',
    skill: 'API design',
    minutes: 5,
    goodAnswer: 'A request ID saved before the charge. The same ID returns the first result.',
    hint: 'What could the client send so the server knows it has seen this request before?',
  },
  {
    id: 'disagreement',
    text: 'Tell us about a time you disagreed with a teammate. What did you do?',
    interviewer: 'hr',
    skill: 'Teamwork',
    minutes: 4,
    goodAnswer: 'A real example. They listened first, agreed on a next step and kept the working relationship.',
    hint: 'Think of one decision where you both wanted something different.',
  },
  {
    id: 'late-release',
    text: 'A release is late and a client is waiting. What do you tell them first?',
    interviewer: 'management',
    skill: 'Ownership',
    minutes: 4,
    goodAnswer: 'The new date and the reason, in plain words, before the client has to ask.',
    hint: 'What would you want to hear if you were the client?',
  },
];

const SALES_ROUNDS: Round[] = [
  round('interview', 'Interview', 'HR, field expert and management', 30, 50),
  round('practical', 'Sales pitch', 'Pitch a product to an AI customer', 15, 30),
  round('discussion', 'Group discussion', '3 to 6 people', 15, 20),
];

const SALES_QUESTIONS: Question[] = [
  {
    id: 'price-objection',
    text: 'A customer says your price is too high. What do you say next?',
    interviewer: 'field',
    skill: 'Problem solving',
    minutes: 5,
    goodAnswer: 'They ask what the customer compares it with, then talk about value before any discount.',
    hint: 'What would you like to know before you talk about the price?',
  },
  {
    id: 'missed-target',
    text: 'Tell us about a month when you missed your target. What did you change?',
    interviewer: 'hr',
    skill: 'Ownership',
    minutes: 4,
    goodAnswer: 'An honest example, the cause they found and one change that helped.',
    hint: 'Pick one month and one thing you did differently afterwards.',
  },
  {
    id: 'two-clients',
    text: 'Two clients want your help at the same moment. How do you choose?',
    interviewer: 'management',
    skill: 'Teamwork',
    minutes: 4,
    goodAnswer: 'They compare urgency, tell both clients what to expect and ask a teammate for help.',
    hint: 'Who could help you, and what does each client need to hear?',
  },
];

export const DEMO_TEMPLATE: InterviewTemplate = {
  id: 'backend-developer',
  jobTitle: 'Backend developer',
  rounds: DEVELOPER_ROUNDS,
  questions: DEVELOPER_QUESTIONS,
};

export const DEMO_STARTERS: (StarterTemplate & Pick<InterviewTemplate, 'rounds' | 'questions'>)[] = [
  {
    id: 'software-developer',
    name: 'Software developer',
    description: 'IT. Interview, coding task, discussion',
    field: 'it',
    rounds: DEVELOPER_ROUNDS,
    questions: DEVELOPER_QUESTIONS,
  },
  {
    id: 'sales-executive',
    name: 'Sales executive',
    description: 'Non-IT. Interview, sales pitch, discussion',
    field: 'marketing',
    rounds: SALES_ROUNDS,
    questions: SALES_QUESTIONS,
  },
];

/** What the demo answers when asked for another question. */
export const DEMO_SUGGESTIONS: Record<Interviewer, string[]> = {
  field: [
    'A payment request is sent twice by mistake. How do you stop a double charge?',
    'An API is slow only at noon. Where do you look first?',
    'How would you change a busy table without stopping the service?',
  ],
  hr: [
    'Tell us about a time you disagreed with a teammate. What did you do?',
    'What feedback changed the way you work?',
    'Tell us about a time you had to learn something quickly.',
  ],
  management: [
    'A release is late and a client is waiting. What do you tell them first?',
    'You have two urgent tasks and time for one. How do you choose?',
    'A teammate keeps missing dates. How do you bring it up?',
  ],
};
