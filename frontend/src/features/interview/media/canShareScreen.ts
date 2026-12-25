import { getPlatform } from './platform';

/** Phones and tablets cannot, even when the browser has the function. */
export function canShareScreen(): boolean {
  if (typeof navigator === 'undefined') return false;
  const { system } = getPlatform();
  return system !== 'ios' && system !== 'android' && typeof navigator.mediaDevices?.getDisplayMedia === 'function';
}
