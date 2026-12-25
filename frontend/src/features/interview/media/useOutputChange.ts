import { useEffect, useEffectEvent } from 'react';

const DEBOUNCE_MS = 500;

/** Where the sound can go, with the name of the standard output. Safari and Firefox may hide outputs, so then the inputs. */
async function readOutputs(): Promise<string> {
  const devices = await navigator.mediaDevices.enumerateDevices().catch(() => []);
  const outputs = devices.filter(({ kind }) => kind === 'audiooutput');
  return (outputs.length > 0 ? outputs : devices.filter(({ kind }) => kind === 'audioinput'))
    .map(({ kind, deviceId, label }) => [kind, deviceId, label].join('|'))
    .sort()
    .join('\n');
}

/** Tells when a headset or a speaker is plugged in or removed. Compares the lists: some browsers report changes that are none. */
export function useOutputChange(isActive: boolean, onChange: () => void) {
  const report = useEffectEvent(onChange);

  useEffect(() => {
    if (!isActive || !navigator.mediaDevices) return;
    let isOver = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let known = readOutputs();
    const compare = async () => {
      const before = known;
      known = readOutputs();
      if ((await before) !== (await known) && !isOver) report();
    };
    const onDeviceChange = () => {
      clearTimeout(timer);
      timer = setTimeout(() => void compare(), DEBOUNCE_MS);
    };
    navigator.mediaDevices.addEventListener('devicechange', onDeviceChange);
    return () => {
      isOver = true;
      clearTimeout(timer);
      navigator.mediaDevices.removeEventListener('devicechange', onDeviceChange);
    };
  }, [isActive]);
}
