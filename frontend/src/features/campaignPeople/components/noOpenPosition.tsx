import { Note } from '@/components/note';

export const getOpenJobs = <J extends { status: 'active' | 'inactive' }>(jobs: readonly J[]) =>
  jobs.filter(({ status }) => status === 'active');

export function NoOpenPosition() {
  return <Note>No position of this campaign takes new people. Open a position in the campaign first.</Note>;
}
