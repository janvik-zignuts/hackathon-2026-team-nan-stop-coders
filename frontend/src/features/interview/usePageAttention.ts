import { useEffect, useEffectEvent } from 'react';

type Handlers = {
  onHidden: () => void;
  /** With the seconds that the page was hidden. */
  onVisible: (seconds: number) => void;
  /** Another window is in front, while this page can still be seen. */
  onBlurred: () => void;
};

/** Notices when the candidate looks at another tab or window. */
export function usePageAttention({ onHidden, onVisible, onBlurred }: Handlers) {
  const hide = useEffectEvent(onHidden);
  const show = useEffectEvent(onVisible);
  const blur = useEffectEvent(onBlurred);

  useEffect(() => {
    let hiddenAt: number | undefined;
    const onChange = () => {
      if (document.hidden) {
        hiddenAt = Date.now();
        hide();
      } else if (hiddenAt !== undefined) {
        show(Math.round((Date.now() - hiddenAt) / 1000));
        hiddenAt = undefined;
      }
    };
    const onBlur = () => {
      if (!document.hidden) blur();
    };
    document.addEventListener('visibilitychange', onChange);
    window.addEventListener('blur', onBlur);
    return () => {
      document.removeEventListener('visibilitychange', onChange);
      window.removeEventListener('blur', onBlur);
    };
  }, []);
}
