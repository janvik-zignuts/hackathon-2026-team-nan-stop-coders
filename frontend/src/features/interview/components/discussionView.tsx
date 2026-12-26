'use client';

import { CheckIcon } from 'lucide-react';
import { useState, type CSSProperties } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { cn } from '@/lib/utils';

import { assignLooks } from '../discussion/looks';
import { STANCE_LABELS } from '../format';
import type { DiscussionViewProps, RoomDiscussion, RoomPhase } from '../types';
import { useChatPanel } from '../useChatPanel';
import { useIsWide } from '../useIsWide';
import { ChatPanel } from './chatPanel';
import { DiscussionPause } from './discussionPause';
import { DiscussionPerson } from './discussionPerson';
import { DiscussionStage } from './discussionStage';
import { RoomCaptions } from './roomCaptions';
import { RoomControls } from './roomControls';
import { RoomFace } from './roomFace';
import { RoomHeader } from './roomHeader';
import { RoomNotices } from './roomNotices';
import { RoomSegment } from './roomSegment';
import { CHAT_WIDTH } from './roomView';

/** Read out once when the phase changes. */
const PHASE_NEWS: Record<RoomPhase, string> = {
  connecting: 'Connecting to the discussion.',
  waiting: 'The others are joining.',
  live: 'You are in the discussion.',
  reconnecting: 'Your connection dropped. We are connecting you again.',
  interviewer_lost: 'The others lost the connection. Please stay here.',
  paused: 'The discussion is paused.',
  ending: 'Finishing the discussion.',
};

const VIEWS = [
  { value: 'table', label: 'Whole table' },
  { value: 'seat', label: 'My seat' },
] as const;
const DEPTHS = [
  { value: '2d', label: '2D' },
  { value: '3d', label: '3D' },
] as const;

/** The group discussion on screen. Draws its props and keeps only what is open and how the table is shown. */
export function DiscussionView(props: DiscussionViewProps) {
  const { info, discussion, phase, microphone, camera, chat, pause, time, isRecording } = props;
  const isWide = useIsWide();
  const [view, setView] = useState<'table' | 'seat'>('table');
  const [depth, setDepth] = useState<'2d' | '3d'>('3d');
  const [canDraw3d, setCanDraw3d] = useState(true);
  const [hasCaptions, setHasCaptions] = useState(true);
  const [isLeaving, setIsLeaving] = useState(false);

  const isPaused = phase === 'paused';
  const is3d = canDraw3d && depth === '3d';
  const panel = useChatPanel({ messages: chat.messages, mustClose: isPaused && !isWide });
  const isCovered = panel.isOpen && !isWide;
  const looks = assignLooks(discussion.people.map(({ name }) => name));

  const renderFace = (name: string) =>
    looks.people[name] ? (
      <DiscussionPerson look={looks.people[name]} className="size-9 shrink-0 rounded-full" />
    ) : (
      <RoomFace name={name} interviewers={[]} />
    );
  const viewChoice = is3d && <RoomSegment label="View of the table" value={view} options={VIEWS} onChange={setView} />;
  const depthChoice = canDraw3d && (
    <RoomSegment label="2D or 3D" value={depth} options={DEPTHS} onChange={setDepth} />
  );
  // `leftS` is for the whole call. Here only the discussion counts.
  const ownTime = time && time.discussionLeftS !== null ? { ...time, leftS: time.discussionLeftS } : null;
  const side = { '--room-side': panel.isOpen && isWide ? CHAT_WIDTH : '0px' } as CSSProperties;

  return (
    <div className="flex h-dvh flex-col overflow-hidden" style={side}>
      <RoomHeader
        info={info}
        isRecording={isRecording}
        time={ownTime}
        limitMinutes={info.discussion?.minutes}
        inert={isCovered}
      />
      <div
        inert={isCovered}
        className="flex shrink-0 flex-wrap items-center justify-between gap-x-6 gap-y-2.5 border-b px-4 py-3 lg:px-6 lg:py-3.5 short:py-1.5"
      >
        <div className="min-w-0">
          <h1 className="text-xl leading-tight break-words lg:text-2xl">{discussion.topic || 'Group discussion'}</h1>
          {discussion.stance !== 'free' && <p className="font-bold">{STANCE_LABELS[discussion.stance]}</p>}
        </div>
        <PhaseList discussion={discussion} />
      </div>
      <div className="relative flex min-h-0 flex-1 flex-col overflow-hidden bg-stage">
        <main inert={isCovered} className="flex min-h-0 flex-1 flex-col">
          <p role="status" className="sr-only">
            {PHASE_NEWS[phase]}
          </p>
          <p role="status" className="sr-only">
            {phase === 'live' && discussion.invitedBy !== null && `${discussion.invitedBy} is asking you.`}
          </p>
          <p role="status" id="room-unread" className="sr-only">
            {panel.unread > 0 && `${panel.unread} new ${panel.unread === 1 ? 'message' : 'messages'} in the chat`}
          </p>
          {props.notices.length > 0 && (
            <div data-lenis-prevent className="mr-(--room-side) max-h-1/2 shrink-0 overflow-y-auto pb-4">
              <RoomNotices notices={props.notices} />
            </div>
          )}
          <div className="relative min-h-0 flex-1 overflow-hidden">
            <DiscussionStage {...props} looks={looks} is3d={is3d} view={view} onFail={() => setCanDraw3d(false)}>
              {viewChoice}
              {depthChoice}
            </DiscussionStage>
          </div>
          <RoomCaptions
            captions={props.captions}
            renderFace={renderFace}
            firstName={info.first_name}
            isOpen={hasCaptions}
          />
        </main>
        {panel.isShown && (
          <ChatPanel
            chat={chat}
            renderFace={renderFace}
            intro="What you write counts as part of the discussion. The hiring team can read it later."
            label="Write to the group"
            isOpen={panel.isOpen}
            isModal={!isWide}
            onClose={panel.close}
            onClosed={panel.remove}
          />
        )}
      </div>
      <RoomControls
        phase={phase}
        microphone={microphone}
        camera={camera}
        hasCaptions={hasCaptions}
        onCaptions={() => setHasCaptions(!hasCaptions)}
        isChatOpen={panel.isOpen}
        unread={panel.unread}
        onChat={panel.isOpen ? panel.close : panel.open}
        chatRef={panel.buttonRef}
        pause={{ isBusy: pause.isBusy, onPause: pause.onPause }}
        start={viewChoice}
        end={depthChoice}
        leaveLabel="End"
        onLeave={() => setIsLeaving(true)}
        inert={isCovered}
      />
      <DiscussionPause
        isOpen={isPaused && !isLeaving && !props.isLocked}
        pause={pause}
        time={time}
        isRecording={isRecording}
        onLeave={() => setIsLeaving(true)}
      />
      <ConfirmDialog
        open={isLeaving && !props.isLocked}
        onOpenChange={setIsLeaving}
        title={discussion.hasInterviewNext ? 'End the whole call?' : 'End the discussion?'}
        description={
          discussion.hasInterviewNext
            ? 'The interview comes after this discussion. If you end now, it does not start, and you cannot come back. What you have said so far is saved.'
            : 'What you have said so far is saved, and you cannot come back.'
        }
        cancelLabel="Stay"
        confirmLabel="Yes, end the call"
        onConfirm={() => {
          setIsLeaving(false);
          props.onLeave();
        }}
      />
    </div>
  );
}

function PhaseList({ discussion: { phase, conclusion, isLast } }: { discussion: RoomDiscussion }) {
  const hasLastWords = conclusion !== 'none' || phase === 'conclusion';
  const parts = ['Introduction', 'Discussion', ...(hasLastWords ? ['Last words'] : [])];
  const isOver = isLast || phase === 'ended';
  const getCurrent = () => {
    if (isOver) return parts.length;
    if (phase === 'conclusion') return 2;
    return phase === 'discussion' ? 1 : 0;
  };
  const current = getCurrent();
  return (
    <ol aria-label="Parts of the discussion" className="flex flex-wrap gap-1.5">
      {parts.map((part, index) => (
        <li
          key={part}
          aria-current={index === current ? 'step' : undefined}
          className={cn(
            'flex min-h-7.5 items-center gap-1.5 rounded-full px-2.5 text-sm font-bold lg:min-h-9 lg:px-3.5 lg:text-base short:min-h-6',
            index < current && 'bg-secondary text-secondary-foreground',
            index === current && 'bg-sun text-sun-foreground',
            index > current && 'text-muted-foreground',
          )}
        >
          {index < current && <CheckIcon aria-hidden className="size-4" />}
          {part}
          {index < current && <span className="sr-only">, done</span>}
        </li>
      ))}
    </ol>
  );
}
