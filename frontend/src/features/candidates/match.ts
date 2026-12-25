import type { CandidateSkill } from './types';

export const isSameSkill = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();

/** Compares a candidate's skills with the ones a job needs. The API does the same when it saves. */
export function getMatch(needed: readonly string[], skills: readonly CandidateSkill[]) {
  const items = needed.map((name) => ({ name, skill: skills.find((skill) => isSameSkill(skill.name, name)) }));
  const hits = items.filter(({ skill }) => skill).length;
  return { items, hits, percent: hits ? Math.round((hits / needed.length) * 95 + 5) : 0 };
}

/** "Node.js, Git" to a list, without empty parts. */
export const splitSkills = (text: string) =>
  text
    .split(/[,;\n]/)
    .map((part) => part.trim())
    .filter(Boolean);
