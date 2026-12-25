import { formatTime } from './formatTime';
import type { Transcript } from './types';

/** Saves the whole transcript as a text file. */
export function downloadTranscript({ candidateId, name, jobTitle, turns }: Transcript) {
  const lines = turns.map(
    ({ at, speaker, text, tag }) => `${formatTime(at)}  ${speaker.name}: ${text}${tag ? ` [${tag.label}]` : ''}`,
  );
  const file = new Blob([`${name}, ${jobTitle}\n\n${lines.join('\n')}\n`], { type: 'text/plain' });
  const url = URL.createObjectURL(file);
  const link = document.createElement('a');
  link.href = url;
  link.download = `${candidateId}-transcript.txt`;
  link.click();
  URL.revokeObjectURL(url);
}
