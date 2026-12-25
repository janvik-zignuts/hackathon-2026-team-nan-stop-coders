import { useSyncExternalStore } from 'react';

import type { MediaState, MediaStore } from '../types';
import { INITIAL_MEDIA_STATE } from './mediaStore';

const getServerState = () => INITIAL_MEDIA_STATE;

export const useMedia = (store: MediaStore): MediaState =>
  useSyncExternalStore(store.subscribe, store.getState, getServerState);
