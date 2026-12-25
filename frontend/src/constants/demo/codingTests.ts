import type {
  CodingProblem,
  CodingReport,
  CodingTest,
  ProblemCheck,
  TestRecipient,
} from '@/features/codingTests/types';

/** Input and answer. The first two are shown to candidates, the rest are hidden. */
const toChecks = (checks: [input: string, expected: string][]): ProblemCheck[] =>
  checks.map(([input, expected], index) => ({ input, expected, isVisible: index < 2 }));

export const DEMO_PROBLEMS: Omit<CodingProblem, 'usedInTests'>[] = [
  {
    id: 'match-each-refund',
    name: 'Match each refund',
    topic: 'Hash maps',
    level: 'easy',
    minutes: 10,
    inputName: 'Payments, refunds',
    inputHint: 'The first list holds payments and the second holds refunds.',
    statement: 'Return the payments that have no refund, in the same order.',
    modelAnswer: `function notRefunded(payments, refunds) {
  const done = new Set(refunds);
  return payments.filter((id) => !done.has(id));
}`,
    checks: toChecks([
      ['[101,102,103], [102]', '[101,103]'],
      ['[7,8], []', '[7,8]'],
      ['[], [4]', '[]'],
      ['[5], [5]', '[]'],
      ['[1,2,3,4], [4,1]', '[2,3]'],
      ['[9,9,3], [9]', '[3]'],
      ['[10,20,30], [40]', '[10,20,30]'],
      ['[6,5,4], [4,5,6]', '[]'],
    ]),
  },
  {
    id: 'busiest-hour',
    name: 'Busiest hour',
    topic: 'Arrays',
    level: 'medium',
    minutes: 15,
    inputName: 'Orders',
    inputHint: 'Each order has a start and an end hour.',
    statement:
      'You get a list of orders. Each one has a start hour and an end hour. Return the hour with the most open orders. If two hours tie, return the earlier one.',
    modelAnswer: `function busiestHour(orders) {
  const open = new Array(24).fill(0);
  for (const [start, end] of orders)
    for (let h = start; h < end; h++) open[h]++;
  return open.indexOf(Math.max(...open));
}`,
    checks: toChecks([
      ['[[9,12],[10,11]]', '10'],
      ['[[9,10],[14,15]]', '9'],
      ['[[9,12],[10,13],[11,14]]', '11'],
      ['[[8,20]]', '8'],
      ['[[13,15],[14,16],[9,10]]', '14'],
      ['[[0,24],[22,23]]', '22'],
      ['[[0,1]]', '0'],
      ['[[23,24]]', '23'],
      ['[[7,9],[8,10],[8,9]]', '8'],
      ['[[6,18],[12,13],[12,20]]', '12'],
    ]),
  },
  {
    id: 'limit-repeat-requests',
    name: 'Limit repeat requests',
    topic: 'Design',
    level: 'hard',
    minutes: 20,
    inputName: 'Requests',
    inputHint: 'Each request has a user and a time in seconds.',
    statement:
      'Allow each user 3 requests in any 60 seconds. Blocked requests do not count. Return true or false for each request.',
    modelAnswer: `function allowed(requests) {
  const recent = new Map();
  return requests.map(([user, time]) => {
    const live = (recent.get(user) || []).filter((t) => time - t < 60);
    const ok = live.length < 3;
    if (ok) live.push(time);
    recent.set(user, live);
    return ok;
  });
}`,
    checks: toChecks([
      ['[["a",0]]', '[true]'],
      ['[["a",0],["a",5],["a",9],["a",12]]', '[true,true,true,false]'],
      ['[["a",0],["b",1],["a",2],["b",3]]', '[true,true,true,true]'],
      ['[["a",0],["a",10],["a",20],["a",50],["a",65]]', '[true,true,true,false,true]'],
      ['[]', '[]'],
      ['[["a",0],["a",1],["a",2],["b",3]]', '[true,true,true,true]'],
      ['[["a",0],["a",59],["a",60],["a",61]]', '[true,true,true,true]'],
      ['[["a",0],["a",60],["a",120],["a",180]]', '[true,true,true,true]'],
      ['[["a",0],["a",10],["a",20],["a",40],["a",70],["a",75]]', '[true,true,true,false,true,true]'],
      ['[["a",10],["a",30],["a",50],["a",69],["a",70]]', '[true,true,true,false,true]'],
      ['[["b",5],["b",5],["b",5],["b",5]]', '[true,true,true,false]'],
      ['[["a",0],["a",30],["a",59],["a",89],["a",90]]', '[true,true,true,true,true]'],
    ]),
  },
  {
    id: 'clean-the-phone-list',
    name: 'Clean the phone list',
    topic: 'Strings',
    level: 'easy',
    minutes: 10,
    inputName: 'Phone numbers',
    inputHint: 'Each phone number is text, written in any style.',
    statement:
      'Keep only the last 10 digits of each phone number. Leave out repeats and numbers with fewer than 10 digits. Keep the order.',
    modelAnswer: `function cleanPhones(phones) {
  const digits = phones.map((phone) => phone.replace(/\\D/g, ''));
  const full = digits.filter((phone) => phone.length >= 10);
  return [...new Set(full.map((phone) => phone.slice(-10)))];
}`,
    checks: toChecks([
      ['["+91 90000 00011"]', '["9000000011"]'],
      ['["90000-00012","9000000012"]', '["9000000012"]'],
      ['["12345"]', '[]'],
      ['[]', '[]'],
      ['["(900) 000-0013","+91 90000 00014"]', '["9000000013","9000000014"]'],
      ['["0 90000 00015","90000 00015"]', '["9000000015"]'],
      ['["phone: 9000000016"]', '["9000000016"]'],
      ['["9000000018","9000000017","9000000018"]', '["9000000018","9000000017"]'],
    ]),
  },
  {
    id: 'next-free-seat',
    name: 'Next free seat',
    topic: 'Arrays',
    level: 'easy',
    minutes: 10,
    inputName: 'Taken seats, wanted seat',
    inputHint: 'The list holds taken seats. The number is the seat a guest asks for.',
    statement: 'Return the seat the guest asks for. If it is taken, return the next free seat after it.',
    modelAnswer: `function nextFreeSeat(taken, wanted) {
  const seats = new Set(taken);
  let seat = wanted;
  while (seats.has(seat)) seat++;
  return seat;
}`,
    checks: toChecks([
      ['[1,2,3], 2', '4'],
      ['[1,3], 2', '2'],
      ['[], 5', '5'],
      ['[5], 5', '6'],
      ['[4,6,5], 4', '7'],
      ['[8,9,11], 8', '10'],
      ['[2,2,3], 2', '4'],
      ['[10], 1', '1'],
      ['[1,2,4,5], 1', '3'],
    ]),
  },
  {
    id: 'undo-the-last-change',
    name: 'Undo the last change',
    topic: 'Stacks',
    level: 'medium',
    minutes: 15,
    inputName: 'Changes',
    inputHint: 'Each change is a word. The word undo removes the last change that is left.',
    statement: 'Return the changes that are left at the end, in order. If there is nothing to undo, do nothing.',
    modelAnswer: `function applyChanges(changes) {
  const kept = [];
  for (const change of changes) {
    if (change === 'undo') kept.pop();
    else kept.push(change);
  }
  return kept;
}`,
    checks: toChecks([
      ['["title","undo"]', '[]'],
      ['["title","image","undo"]', '["title"]'],
      ['["undo","title"]', '["title"]'],
      ['[]', '[]'],
      ['["a","b","undo","undo"]', '[]'],
      ['["a","undo","b"]', '["b"]'],
      ['["a","b","c"]', '["a","b","c"]'],
      ['["a","undo","undo","b"]', '["b"]'],
      ['["a","b","undo","c","undo"]', '["a"]'],
      ['["undo"]', '[]'],
    ]),
  },
  {
    id: 'split-the-bill-fairly',
    name: 'Split the bill fairly',
    topic: 'Maths',
    level: 'medium',
    minutes: 15,
    inputName: 'Total, people',
    inputHint: 'The first number is the bill in rupees. The second is the number of people.',
    statement: 'Split the bill into whole rupees. Shares may differ by at most 1, and the larger shares come first.',
    modelAnswer: `function splitBill(total, people) {
  const share = Math.floor(total / people);
  const extra = total % people;
  return Array.from({ length: people }, (_, i) => (i < extra ? share + 1 : share));
}`,
    checks: toChecks([
      ['100, 3', '[34,33,33]'],
      ['90, 3', '[30,30,30]'],
      ['1, 2', '[1,0]'],
      ['0, 4', '[0,0,0,0]'],
      ['7, 1', '[7]'],
      ['10, 4', '[3,3,2,2]'],
      ['999, 2', '[500,499]'],
      ['5, 5', '[1,1,1,1,1]'],
      ['3, 5', '[1,1,1,0,0]'],
      ['250, 6', '[42,42,42,42,41,41]'],
      ['101, 10', '[11,10,10,10,10,10,10,10,10,10]'],
    ]),
  },
  {
    id: 'stock-across-warehouses',
    name: 'Stock across warehouses',
    topic: 'Hash maps',
    level: 'medium',
    minutes: 20,
    inputName: 'Warehouses',
    inputHint: 'Each warehouse is a list of items with a count.',
    statement:
      'Add up the stock of every item across all warehouses. Return the items with their totals, sorted by name.',
    modelAnswer: `function totalStock(warehouses) {
  const totals = new Map();
  for (const [item, count] of warehouses.flat())
    totals.set(item, (totals.get(item) || 0) + count);
  return [...totals].sort(([a], [b]) => (a < b ? -1 : 1));
}`,
    checks: toChecks([
      ['[[["pen",4],["book",2]],[["pen",1]]]', '[["book",2],["pen",5]]'],
      ['[[["pen",3]]]', '[["pen",3]]'],
      ['[]', '[]'],
      ['[[],[]]', '[]'],
      ['[[["bag",1]],[["bag",1]],[["bag",1]]]', '[["bag",3]]'],
      ['[[["pen",0]],[["pen",5]]]', '[["pen",5]]'],
      ['[[["tape",2],["ink",7]]]', '[["ink",7],["tape",2]]'],
      ['[[["ink",1],["ink",2]]]', '[["ink",3]]'],
      ['[[["c",1]],[["b",1]],[["a",1]]]', '[["a",1],["b",1],["c",1]]'],
      ['[[["pen",10]],[["book",20]]]', '[["book",20],["pen",10]]'],
      ['[[["pen",2],["bag",3]],[["bag",4],["pen",5]]]', '[["bag",7],["pen",7]]'],
      ['[[["ink",9]],[]]', '[["ink",9]]'],
    ]),
  },
  {
    id: 'order-the-build-steps',
    name: 'Order the build steps',
    topic: 'Graphs',
    level: 'hard',
    minutes: 25,
    inputName: 'Steps, rules',
    inputHint: 'The first list holds the steps. Each rule has a step and the step that must come after it.',
    statement:
      'Return an order that follows every rule. When several steps can go next, take the first by name. If no order works, return an empty list.',
    modelAnswer: `function buildOrder(steps, rules) {
  const waiting = new Set([...steps].sort());
  const order = [];
  while (waiting.size) {
    const next = [...waiting].find(
      (step) => !rules.some(([before, after]) => after === step && waiting.has(before)),
    );
    if (next === undefined) return [];
    waiting.delete(next);
    order.push(next);
  }
  return order;
}`,
    checks: toChecks([
      ['["test","build"], [["build","test"]]', '["build","test"]'],
      ['["b","a"], []', '["a","b"]'],
      ['["a","b"], [["a","b"],["b","a"]]', '[]'],
      ['[], []', '[]'],
      ['["a"], []', '["a"]'],
      ['["c","b","a"], [["c","a"]]', '["b","c","a"]'],
      ['["a","b","c"], [["b","a"],["c","b"]]', '["c","b","a"]'],
      ['["ship","test","build"], [["build","test"],["test","ship"]]', '["build","test","ship"]'],
      ['["a","b","c","d"], [["d","a"]]', '["b","c","d","a"]'],
      ['["a","b","c"], [["a","b"],["b","c"],["c","a"]]', '[]'],
      ['["x","y"], [["y","x"]]', '["y","x"]'],
      ['["a","b","c","d"], [["a","c"],["b","c"],["c","d"]]', '["a","b","c","d"]'],
    ]),
  },
  {
    id: 'cheapest-set-of-coupons',
    name: 'Cheapest set of coupons',
    topic: 'Dynamic programming',
    level: 'hard',
    minutes: 25,
    inputName: 'Coupons, target',
    inputHint: 'Each coupon has a saving and a cost. The number is the saving you need.',
    statement:
      'Use each coupon at most once. Return the lowest cost that saves at least the target. If no set is enough, return -1.',
    modelAnswer: `function cheapestCoupons(coupons, target) {
  const best = new Array(target + 1).fill(Infinity);
  best[0] = 0;
  for (const [saving, cost] of coupons)
    for (let goal = target; goal > 0; goal--)
      best[goal] = Math.min(best[goal], best[Math.max(0, goal - saving)] + cost);
  return best[target] === Infinity ? -1 : best[target];
}`,
    checks: toChecks([
      ['[[5,3],[4,2]], 5', '3'],
      ['[[5,3],[4,2]], 9', '5'],
      ['[[5,3]], 6', '-1'],
      ['[], 0', '0'],
      ['[], 3', '-1'],
      ['[[10,8],[6,3],[5,4]], 10', '7'],
      ['[[1,1],[1,1],[1,1]], 2', '2'],
      ['[[3,5],[3,4]], 3', '4'],
      ['[[2,1],[3,2],[4,3]], 7', '5'],
      ['[[7,7],[4,3],[3,3]], 7', '6'],
      ['[[100,1]], 5', '1'],
      ['[[2,2],[2,2],[5,5]], 6', '7'],
    ]),
  },
];

export const DEMO_CODING_TEST: CodingTest = {
  jobTitle: 'Backend developer',
  name: 'Backend coding test',
  limitMinutes: 45,
  linkDays: 5,
  problemIds: ['match-each-refund', 'busiest-hour', 'limit-repeat-requests'],
  languages: ['JavaScript', 'Python', 'Java'],
  allowsExtraTime: true,
  allowsHints: false,
};

export const DEMO_RECIPIENTS: TestRecipient[] = [
  { id: 'sana-mirza', name: 'Sana Mirza', link: 'verviq.example/t/sana-4c9p' },
  { id: 'asha-shah', name: 'Asha Shah', link: 'verviq.example/t/asha-4c9p' },
  { id: 'rohan-mehta', name: 'Rohan Mehta', link: 'verviq.example/t/rohan-4c9p' },
];

export const DEMO_CODING_REPORTS: CodingReport[] = [
  {
    candidateId: 'asha-shah',
    name: 'Asha Shah',
    testName: 'Backend coding test',
    takenAt: '2026-12-24',
    minutesUsed: 41,
    limitMinutes: 45,
    language: 'JavaScript',
    headline: 'Two problems solved, one nearly there',
    summary: 'The request limiter has one mistake, on line 7. Ask Asha to find it with you.',
    teamNote: '',
    problems: [
      {
        id: 'match-each-refund',
        name: 'Match each refund',
        minutes: 9,
        runs: 3,
        checkCount: 8,
        passedCount: 8,
        statement: 'Return the payments that have no refund, in the same order.',
        code: `function notRefunded(payments, refunds) {
  const done = new Set(refunds);
  return payments.filter(id => !done.has(id));
}`,
        notes: [
          {
            title: 'Right tool for the job',
            text: 'A set makes each look-up quick, even with a long list.',
            lines: [2],
          },
          { title: 'Short and clear', text: 'Three lines, with names that explain themselves.', lines: [1, 2, 3] },
        ],
        suggestedQuestion: 'Why did you use a set here and not a list?',
        isQuestionAdded: false,
        inputName: 'Payments, refunds',
        failedChecks: [],
      },
      {
        id: 'busiest-hour',
        name: 'Busiest hour',
        minutes: 13,
        runs: 5,
        checkCount: 10,
        passedCount: 10,
        statement: 'Return the hour with the most open orders. If two hours tie, return the earlier one.',
        code: `function busiestHour(orders) {
  const open = new Array(24).fill(0);
  for (const [start, end] of orders) {
    for (let h = start; h < end; h++) {
      open[h]++;
    }
  }
  return open.indexOf(Math.max(...open));
}`,
        notes: [
          {
            title: 'Handles the tie well',
            text: 'indexOf returns the first match, so the earlier hour wins.',
            lines: [8],
          },
          {
            title: 'Tied to 24 hours',
            text: 'It works here. It would need a change for orders that run past midnight.',
            lines: [2],
          },
        ],
        suggestedQuestion: 'What would you change if an order could run past midnight?',
        isQuestionAdded: false,
        inputName: 'Orders',
        failedChecks: [],
      },
      {
        id: 'limit-repeat-requests',
        name: 'Limit repeat requests',
        minutes: 19,
        runs: 11,
        checkCount: 12,
        passedCount: 9,
        statement: 'Allow each user 3 requests in any 60 seconds. Blocked requests do not count.',
        code: `function allowed(requests) {
  const recent = new Map();
  return requests.map(([user, time]) => {
    const times = recent.get(user) || [];
    const live = times.filter(t => time - t < 60);
    const ok = live.length < 3;
    live.push(time);
    recent.set(user, live);
    return ok;
  });
}`,
        notes: [
          {
            title: 'Blocked requests are counted',
            text: 'Line 7 saves the time even when the request was blocked, so the user waits too long.',
            lines: [7],
          },
          {
            title: 'Good structure',
            text: 'Old times are cleared as it goes, so the list stays short.',
            lines: [4, 5],
          },
        ],
        suggestedQuestion: 'A user is blocked, waits, and is blocked again. Which line causes that?',
        isQuestionAdded: false,
        inputName: 'Requests at, in seconds',
        failedChecks: [
          {
            checkNumber: 4,
            input: '0, 10, 20, 50, 65',
            answer: 'yes, yes, yes, no, no',
            expected: 'yes, yes, yes, no, yes',
          },
          {
            checkNumber: 9,
            input: '0, 10, 20, 40, 70, 75',
            answer: 'yes, yes, yes, no, yes, no',
            expected: 'yes, yes, yes, no, yes, yes',
          },
          {
            checkNumber: 10,
            input: '10, 30, 50, 69, 70',
            answer: 'yes, yes, yes, no, no',
            expected: 'yes, yes, yes, no, yes',
          },
        ],
      },
    ],
    results: [
      { candidateId: 'asha-shah', name: 'Asha Shah', passedCount: 27, checkCount: 30 },
      { candidateId: 'rohan-mehta', name: 'Rohan Mehta', passedCount: 22, checkCount: 30 },
      { candidateId: 'dev-rathod', name: 'Dev Rathod', passedCount: 19, checkCount: 30 },
    ],
  },
];
