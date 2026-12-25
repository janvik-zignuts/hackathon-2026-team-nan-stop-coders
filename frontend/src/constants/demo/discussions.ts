import type { DiscussionSetup, DiscussionTopic } from '@/features/discussions/types';

export const DEMO_DISCUSSION_SETUP: DiscussionSetup = {
  topics: [
    { id: 'ai-code', title: 'Should small teams use AI to write code?', field: 'IT', minutes: 15 },
    { id: 'remote-work', title: 'Is remote work good for new joiners?', field: 'Any field', minutes: 15 },
    {
      id: 'price-or-service',
      title: 'Price or service: what keeps a customer?',
      field: 'Marketing and sales',
      minutes: 12,
    },
  ],
  people: [
    { candidateId: 'asha-shah', name: 'Asha Shah', jobTitle: 'Backend developer' },
    { candidateId: 'rohan-mehta', name: 'Rohan Mehta', jobTitle: 'Backend developer' },
    { candidateId: 'dev-rathod', name: 'Dev Rathod', jobTitle: 'Backend developer' },
    { candidateId: 'sana-mirza', name: 'Sana Mirza', jobTitle: 'Backend developer' },
    { candidateId: 'priya-nair', name: 'Priya Nair', jobTitle: 'Sales executive' },
    { candidateId: 'neha-kulkarni', name: 'Neha Kulkarni', jobTitle: 'Sales executive' },
    { candidateId: 'imran-shaikh', name: 'Imran Shaikh', jobTitle: 'Accounts associate' },
    { candidateId: 'karan-patel', name: 'Karan Patel', jobTitle: 'Accounts associate' },
  ],
  chosenIds: ['asha-shah', 'rohan-mehta', 'dev-rathod', 'sana-mirza'],
  scoringPoints: [
    'Communication',
    'Confidence',
    'Knowledge',
    'Logic',
    'Listening',
    'Leadership',
    'Teamwork',
    'Use of time',
  ],
};

export const DEMO_SUGGESTED_TOPICS: DiscussionTopic[] = [
  { id: 'fix-or-rebuild', title: 'Old software: fix it or build it again?', field: 'IT', minutes: 15 },
  { id: 'speed-or-quality', title: 'Is it better to finish early or to finish well?', field: 'Any field', minutes: 15 },
];
