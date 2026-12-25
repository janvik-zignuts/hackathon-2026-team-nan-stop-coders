import { notify } from '@/lib/notify';

/** Copies a value and says which one, such as "Account number copied.". */
export async function copyText(text: string, name: string) {
  try {
    await navigator.clipboard.writeText(text);
    notify.success(`${name} copied.`);
  } catch {
    notify.danger(`Could not copy. Select the ${name.toLowerCase()} and copy it.`);
  }
}
