import { useEffect, useState } from 'react';

import type { SelectOption } from '@/components/selectField';

import type { MediaKind } from '../types';

const INPUTS = { microphone: 'audioinput', camera: 'videoinput' } as const;
/** Chrome lists these beside the real device that they point to. */
const ALIASES = ['default', 'communications'];
const DEBOUNCE_MS = 500;

/**
 * The devices to choose from. Browsers hide the names until the permission, and some do it for each kind,
 * so `onCount`, the number of devices that are on, reads the list again when it changes.
 */
export function useDeviceOptions(onCount: number) {
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);

  useEffect(() => {
    if (onCount === 0) return;
    let isOver = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const read = async () => {
      const found = await navigator.mediaDevices.enumerateDevices().catch(() => []);
      if (!isOver) setDevices(found);
    };
    // One headset gives several events.
    const onChange = () => {
      clearTimeout(timer);
      timer = setTimeout(() => void read(), DEBOUNCE_MS);
    };
    void read();
    navigator.mediaDevices.addEventListener('devicechange', onChange);
    return () => {
      isOver = true;
      clearTimeout(timer);
      navigator.mediaDevices.removeEventListener('devicechange', onChange);
    };
  }, [onCount]);

  return (kind: MediaKind, deviceId: string | null): { options: SelectOption[]; value: string | null } => {
    const named = devices.filter((device) => device.kind === INPUTS[kind] && device.deviceId && device.label);
    const real = named.filter((device) => !ALIASES.includes(device.deviceId));
    const current = named.find((device) => device.deviceId === deviceId);
    const match =
      real.find((device) => device === current) ?? real.find((device) => device.groupId === current?.groupId);
    return {
      options: real.map((device) => ({ value: device.deviceId, label: device.label })),
      value: match?.deviceId ?? null,
    };
  };
}
