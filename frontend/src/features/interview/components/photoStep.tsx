'use client';

import {
  ArrowRightIcon,
  CameraIcon,
  CheckIcon,
  GlassesIcon,
  LockIcon,
  RotateCcwIcon,
  ScanFaceIcon,
  SparklesIcon,
  SunIcon,
} from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { MediaHelp } from '../media/mediaHelp';
import { useMedia } from '../media/useMedia';
import type { MediaStore, StepPosition } from '../types';
import { CameraPicture } from './cameraPicture';
import { LobbyList } from './lobbyList';
import { StepFooter } from './stepFooter';
import { HeroAccent, StepHero } from './stepHero';

const TIPS = [
  { icon: ScanFaceIcon, text: 'Look straight at the camera, with your head and shoulders in the picture.' },
  { icon: SunIcon, text: 'Use soft, even light. Do not sit with a bright window behind you.' },
  { icon: GlassesIcon, text: 'Take off sunglasses or a cap.' },
  { icon: SparklesIcon, text: 'Choose a calm, tidy background.' },
];

const CORNERS = [
  'top-4 left-4 rounded-tl-lg border-t-4 border-l-4',
  'top-4 right-4 rounded-tr-lg border-t-4 border-r-4',
  'bottom-4 left-4 rounded-bl-lg border-b-4 border-l-4',
  'right-4 bottom-4 rounded-br-lg border-r-4 border-b-4',
];

type PhotoStepProps = { media: MediaStore; position: StepPosition; onDone: () => void };

/**
 * A trial photo, so that people see how they look before the call. The backend takes no photo here, so it only lives
 * on this canvas and is gone with the step. That is also why nobody has to take one.
 */
export function PhotoStep({ media, position, onDone }: PhotoStepProps) {
  const { camera } = useMedia(media);
  const [isSeen, setIsSeen] = useState(false);
  const [isTaken, setIsTaken] = useState(false);
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const isOn = camera.status === 'on' && isSeen;

  useEffect(() => {
    // Loaded before the click. Waiting for it after the click could cost the permission that the click gives.
    void import('livekit-client').catch(() => undefined);
  }, []);

  // The microphone too, so that the browser asks once for both.
  const turnOn = () => void media.open({ camera: true });

  const takePhoto = () => {
    if (isTaken) {
      setIsTaken(false);
      return;
    }
    const video = videoRef.current;
    const canvas = canvasRef.current;
    const context = canvas?.getContext('2d');
    if (!isOn || !video?.videoWidth || !canvas || !context) return;
    // The same part as on screen: the middle, upright, as in a mirror.
    const height = video.videoHeight;
    const width = Math.min(video.videoWidth, Math.round((height * 3) / 4));
    canvas.width = width;
    canvas.height = height;
    context.translate(width, 0);
    context.scale(-1, 1);
    context.drawImage(video, (video.videoWidth - width) / 2, 0, width, height, 0, 0, width, height);
    setIsTaken(true);
  };

  return (
    <div className="flex flex-1 flex-col gap-8 duration-500 fade-in-0 slide-in-from-bottom-2 motion-safe:animate-in">
      <StepHero
        position={position}
        title={
          <>
            Take a <HeroAccent>photo</HeroAccent> of yourself
          </>
        }
        text="See how you look before the call. Your browser asks if we may use your camera and microphone. Press Allow."
      />
      <SplitLayout className="panel:grid-cols-2 panel:gap-8">
        <div className="mx-auto flex w-full max-w-sm flex-col items-center gap-4">
          <div className="relative w-full overflow-hidden rounded-xl">
            <CameraPicture
              camera={camera}
              className="aspect-3/4"
              onSeen={(video) => {
                videoRef.current = video;
                setIsSeen(true);
              }}
              onTurnOn={turnOn}
            >
              <span
                aria-hidden
                className="absolute top-[14%] left-1/2 aspect-3/4 w-3/5 -translate-x-1/2 rounded-[50%] border-3 border-dashed border-background"
              />
            </CameraPicture>
            <canvas
              ref={canvasRef}
              role="img"
              aria-label="Your photo"
              className={cn('absolute inset-0 size-full object-cover', !isTaken && 'hidden')}
            />
            {(isOn || isTaken) &&
              CORNERS.map((corner) => (
                <span key={corner} aria-hidden className={cn('absolute size-9 border-sun', corner)} />
              ))}
            {isTaken && (
              <Badge variant="success" className="absolute top-6 left-1/2 -translate-x-1/2">
                <CheckIcon aria-hidden />
                Taken
              </Badge>
            )}
          </div>
          <p role="status" className="text-center">
            {isTaken
              ? 'Looks good? Take it again or continue.'
              : isOn
                ? 'Put your face inside the oval.'
                : 'Turn on your camera to start.'}
          </p>
          <Button
            type="button"
            size="lg"
            variant={isTaken ? 'outline' : 'default'}
            focusableWhenDisabled
            disabled={!isTaken && !isOn}
            onClick={takePhoto}
          >
            {isTaken ? <RotateCcwIcon aria-hidden /> : <CameraIcon aria-hidden />}
            {isTaken ? 'Take it again' : 'Take photo'}
          </Button>
        </div>
        <div className="flex min-w-0 flex-col gap-6">
          {camera.issue && <MediaHelp issue={camera.issue} takesFocus onCheck={turnOn} />}
          <Panel tone="mint">
            <h2>For a good picture</h2>
            <LobbyList items={TIPS} />
          </Panel>
          <Panel tone="muted">
            <LobbyList
              items={[
                {
                  icon: LockIcon,
                  text: 'This photo is only for you. We do not send or save it, and it is gone when you go on.',
                },
              ]}
            />
          </Panel>
        </div>
      </SplitLayout>
      <StepFooter title="Devices" text="Check your camera and microphone.">
        {!isTaken && (
          <Button type="button" size="lg" variant="ghost" onClick={onDone}>
            Skip the photo
          </Button>
        )}
        <Button type="button" size="lg" disabled={!isTaken} onClick={onDone}>
          Continue
          <ArrowRightIcon aria-hidden />
        </Button>
      </StepFooter>
    </div>
  );
}
