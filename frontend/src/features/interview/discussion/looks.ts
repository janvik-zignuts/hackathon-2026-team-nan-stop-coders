import type { DiscussionLook } from './discuss3d';

type Pool = 'women' | 'men';

/** In the order in which they are given away. Sana comes last, because the candidate sits in her place. */
const LOOKS: Record<Pool, DiscussionLook[]> = {
  women: ['nandini', 'kavya', 'sana'],
  men: ['ishaan', 'arjun', 'farhan', 'dev'],
};
const ALL = [...LOOKS.women, ...LOOKS.men];

/** The names that the backend gives by itself, with a matching voice (backend/src/group_discussions). */
const STANDARD_NAMES: Partial<Record<string, Pool>> = {
  nandini: 'women',
  riya: 'women',
  meera: 'women',
  tara: 'women',
  isha: 'women',
  leela: 'women',
  diya: 'women',
  ishaan: 'men',
  arjun: 'men',
  kabir: 'men',
  vikram: 'men',
  dev: 'men',
  aditya: 'men',
  nikhil: 'men',
};

export type DiscussionLooks = { people: Record<string, DiscussionLook>; candidate: DiscussionLook };

/**
 * Who looks like whom. The API sends no look, so it comes from the names alone: the same names give the same people
 * before the call and in it. A name that the hiring team made up gets what is left.
 */
export function assignLooks(names: string[]): DiscussionLooks {
  const people: Record<string, DiscussionLook> = {};
  const free = new Set(ALL);
  const give = (name: string, look: DiscussionLook) => {
    people[name] = look;
    free.delete(look);
  };
  const next = (looks: DiscussionLook[]) => looks.find((look) => free.has(look));

  const sorted = [...new Set(names)].sort();
  // First those who are drawn under their own name, then the other standard names, then the rest.
  for (const name of sorted) {
    const own = ALL.find((look) => look === name.toLowerCase());
    if (own && free.has(own)) give(name, own);
  }
  for (const name of sorted) {
    const pool = STANDARD_NAMES[name.toLowerCase()];
    const look = pool && next(LOOKS[pool]);
    if (look && !people[name]) give(name, look);
  }
  sorted
    .filter((name) => !people[name])
    .forEach((name, index) => give(name, next([...ALL].sort(byCandidateLast)) ?? ALL[index % ALL.length]));

  return { people, candidate: free.has('sana') ? 'sana' : (next(ALL) ?? 'sana') };
}

const byCandidateLast = (one: DiscussionLook, other: DiscussionLook) =>
  Number(one === 'sana') - Number(other === 'sana');
