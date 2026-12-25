import { useEffect, useEffectEvent, useRef, useState, useSyncExternalStore } from 'react';

// The browser's own speech tools. TypeScript has no types for the listening part.
type RecognitionResult = { isFinal: boolean; 0: { transcript: string } };
type RecognitionEvent = { resultIndex: number; results: ArrayLike<RecognitionResult> };
type Recognition = {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: RecognitionEvent) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  abort: () => void;
};
type RecognitionClass = new () => Recognition;

const LANGUAGE = 'en-IN';

const recognitionClass = () => {
  const browser = window as { SpeechRecognition?: RecognitionClass; webkitSpeechRecognition?: RecognitionClass };
  return browser.SpeechRecognition ?? browser.webkitSpeechRecognition;
};

const never = () => () => {};

/** Whether this browser can turn speech into text. False on the server and in browsers such as Firefox. */
export const useCanListen = () =>
  useSyncExternalStore(
    never,
    () => !!recognitionClass(),
    () => false,
  );

/** Reads text aloud. `speak` stops what is being said, and calls `onEnd` when the text was said or cannot be. */
export function useSpeaker() {
  const [isSpeaking, setIsSpeaking] = useState(false);
  // Kept, because some browsers forget to say "end" for an utterance nobody holds.
  const current = useRef<SpeechSynthesisUtterance | null>(null);

  const stop = () => {
    current.current = null;
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    setIsSpeaking(false);
  };

  const speak = (text: string, onEnd?: () => void) => {
    if (!('speechSynthesis' in window)) return onEnd?.();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = LANGUAGE;
    const finish = () => {
      if (current.current !== utterance) return;
      current.current = null;
      setIsSpeaking(false);
      onEnd?.();
    };
    utterance.onend = finish;
    utterance.onerror = finish;
    window.speechSynthesis.cancel();
    current.current = utterance;
    setIsSpeaking(true);
    window.speechSynthesis.speak(utterance);
  };

  useEffect(
    () => () => {
      current.current = null;
      if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    },
    [],
  );

  return { isSpeaking, speak, stop };
}

/** Turns speech into text while `isOn`. `onText` gets each finished piece, and `interim` is what is being said now. */
export function useListener({
  isOn,
  onText,
  onProblem,
}: {
  isOn: boolean;
  onText: (text: string) => void;
  /** Listening stopped for good, such as when the microphone is blocked. */
  onProblem: (message: string) => void;
}) {
  const [interim, setInterim] = useState('');
  const addText = useEffectEvent(onText);
  const fail = useEffectEvent(onProblem);

  useEffect(() => {
    const RecognitionTool = recognitionClass();
    if (!isOn || !RecognitionTool) return;
    let isStopped = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const recognition = new RecognitionTool();
    recognition.lang = LANGUAGE;
    recognition.continuous = true;
    recognition.interimResults = true;

    recognition.onresult = (event) => {
      let open = '';
      for (let index = event.resultIndex; index < event.results.length; index += 1) {
        const result = event.results[index];
        if (result.isFinal) addText(result[0].transcript.trim());
        else open += result[0].transcript;
      }
      setInterim(open);
    };
    recognition.onerror = ({ error }) => {
      if (isStopped || error === 'no-speech' || error === 'aborted') return;
      isStopped = true;
      fail(
        error === 'not-allowed' || error === 'service-not-allowed'
          ? 'Your browser blocks the microphone. Allow it beside the web address, or type your answer.'
          : error === 'audio-capture'
            ? 'We cannot find a microphone. Connect one, or type your answer.'
            : 'We cannot hear you right now. Please type your answer.',
      );
    };
    // Browsers stop after a silence. A person who is thinking is not finished.
    recognition.onend = () => {
      setInterim('');
      if (!isStopped) timer = setTimeout(() => !isStopped && recognition.start(), 250);
    };
    recognition.start();

    return () => {
      isStopped = true;
      clearTimeout(timer);
      recognition.abort();
      setInterim('');
    };
  }, [isOn]);

  return interim;
}
