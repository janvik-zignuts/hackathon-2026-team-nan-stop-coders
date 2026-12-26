import * as z from 'zod';

// Messages between this page and the interviewers, inside the LiveKit room. The contract is
// backend/docs/verviq-live-interview-contract.md. Unknown types are ignored, so the agent can add new ones.

export const ROOM_TOPIC = 'verviq.events';

const question = z.object({
  question_id: z.string(),
  number: z.number(),
  text: z.string(),
  is_practical: z.boolean(),
});
const time = {
  time_left_s: z.number(),
  is_paused: z.boolean(),
  pause_left_s: z.number(),
  /** Only during a group discussion. `time_left_s` is for the whole call. */
  discussion_time_left_s: z.number().optional(),
};
const discussion = z.object({
  phase: z.string(),
  topic: z.string(),
  candidate_stance: z.enum(['free', 'assigned_for', 'assigned_against']).catch('free'),
  has_interview_next: z.boolean(),
  participants: z.array(z.object({ participant_id: z.string(), display_name: z.string(), is_moderator: z.boolean() })),
});

const envelope = <T extends string, P extends z.ZodType>(type: T, payload: P) =>
  z.object({ v: z.literal(1), id: z.string(), type: z.literal(type), at: z.string(), seq: z.number(), payload });

const agentEvent = z.discriminatedUnion('type', [
  envelope(
    'interview.state_changed',
    z.object({ phase: z.string(), question: question.nullable(), is_recording: z.boolean(), ...time }),
  ),
  envelope('interview.question_started', question),
  envelope('interview.question_completed', z.object({ question_id: z.string(), status: z.string() })),
  envelope('interview.agent_changed', z.object({ display_name: z.string() })),
  envelope(
    'interview.chat_message',
    z.object({
      message_id: z.string(),
      question_id: z.string().nullable(),
      text: z.string(),
      is_code: z.boolean(),
    }),
  ),
  envelope('interview.chat_received', z.object({ message_id: z.string() })),
  envelope('interview.timer_sync', z.object(time)),
  envelope('interview.recording_changed', z.object({ state: z.string() })),
  envelope('interview.paused', z.object({ reason: z.string(), left_s: z.number() })),
  envelope('interview.resumed', z.object({ left_s: z.number() })),
  envelope('interview.completed', z.object({ reason: z.string() })),
  envelope('interview.error', z.object({ message: z.string() })),
  envelope('interview.warning', z.object({ code: z.string(), message_id: z.string().optional() })),
  envelope('discussion.state_changed', discussion),
  envelope('discussion.speaker_changed', z.object({ speaker_id: z.string() })),
  envelope('discussion.candidate_invited', z.object({ speaker_id: z.string() })),
  envelope('discussion.mute_reminder', z.object({ reason: z.string() })),
  envelope('discussion.completed', z.object({ next: z.string() })),
]);

export type AgentEvent = z.infer<typeof agentEvent>;
export type RoomQuestion = z.infer<typeof question>;
export type DiscussionState = z.infer<typeof discussion>;

export function readAgentEvent(data: Uint8Array): AgentEvent | undefined {
  try {
    return agentEvent.safeParse(JSON.parse(new TextDecoder().decode(data))).data;
  } catch {
    return undefined;
  }
}

const proctorWarning = envelope('proctor.warning', z.object({ code: z.string(), text: z.string() })).extend({
  sender: z.literal('proctor'),
});

/** A tip from the camera checks, such as a dark room or a phone in the picture. The server itself sends it. */
export function readProctorWarning(data: Uint8Array) {
  try {
    return proctorWarning.safeParse(JSON.parse(new TextDecoder().decode(data))).data;
  } catch {
    return undefined;
  }
}

/** Every message from the page is a wish. The agent checks it and decides what happens. */
export type PageEvent =
  | { type: 'candidate.ready'; payload: Record<string, never> }
  | { type: 'candidate.chat_message'; payload: { text: string; is_code: boolean; question_id: string | null } }
  | { type: 'candidate.typing_changed'; payload: { is_typing: boolean } }
  | { type: 'candidate.visibility_changed'; payload: { is_visible: boolean } }
  | { type: 'candidate.pause_requested'; payload: Record<string, never> }
  | { type: 'candidate.resume_requested'; payload: Record<string, never> }
  | { type: 'candidate.end_requested'; payload: Record<string, never> }
  /** Heard on this page only, while the microphone is off. No sound is sent. */
  | { type: 'candidate.speaking_while_muted'; payload: Record<string, never> };

// The agent drops everything above 16 kB, and a LiveKit packet holds a little less.
const MAX_BYTES = 14_000;
const MAX_CHAT_LENGTH = 10_000;

/** Whether a chat message goes through in one piece, with everything around it. */
export const fitsInRoom = (text: string, data: Uint8Array) =>
  text.length <= MAX_CHAT_LENGTH && data.length <= MAX_BYTES;

export function writePageEvent(event: PageEvent, details: { id: string; sessionId: string; sender: string }) {
  const { id, sessionId, sender } = details;
  const message = { v: 1, id, interview_id: sessionId, sender, at: new Date().toISOString(), seq: 0, ...event };
  return new TextEncoder().encode(JSON.stringify(message));
}
