import { notify } from '@/lib/notify';

/** Copies a link and tells the user whether it worked. */
export async function copyLink(link: string) {
  try {
    await navigator.clipboard.writeText(link);
    notify.success('Link copied.');
  } catch {
    notify.danger('Could not copy. Select the link and copy it.');
  }
}
