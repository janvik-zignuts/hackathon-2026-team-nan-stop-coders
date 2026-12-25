import type { NeededSkill } from './types';

export const isSameSkill = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();

// The API counts a required skill twice.
const getWeight = (skills: readonly NeededSkill[]) =>
  skills.reduce((sum, { need }) => sum + (need === 'required' ? 2 : 1), 0);

/** A preview while the form is edited. The saved match comes from the API. */
export function getMatch<T extends { name: string }>(needed: readonly NeededSkill[], skills: readonly T[]) {
  const items = needed.map(({ name, need }) => ({
    name,
    need,
    skill: skills.find((skill) => isSameSkill(skill.name, name)),
  }));
  const found = items.filter(({ skill }) => skill);
  return {
    items,
    hits: found.length,
    percent: needed.length ? Math.round((getWeight(found) / getWeight(needed)) * 100) : 0,
  };
}

/** "Node.js, Git" to a list, without empty parts. */
export const splitSkills = (text: string) =>
  text
    .split(/[,;|\n]/)
    .map((part) => part.trim())
    .filter(Boolean);
