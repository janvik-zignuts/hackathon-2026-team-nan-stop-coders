/** The people that the scene can draw. */
export type DiscussionLook = 'nandini' | 'ishaan' | 'arjun' | 'farhan' | 'kavya' | 'dev' | 'sana';

export type ScenePerson = {
  /** Also the `data-gd` of the label that follows this person. */
  id: string;
  look: DiscussionLook;
  /** On the name plate, with `sub` below it. */
  name: string;
  sub?: string;
};

export type SceneState = {
  /** From above, or from the candidate's own chair. */
  view: 'table' | 'seat';
  /** The ID of who speaks. Empty for nobody. */
  speaker: string;
  /** The ID of who the speaker looks at. */
  to: string;
  states: Record<string, 'speaking' | 'asked'>;
  paused: boolean;
  /** Moves the picture up or to the side, as a part of its size. */
  shift: number;
  shiftX: number;
};

export type SceneOptions = SceneState & {
  /** The first one is the candidate, who sits at the front. Fixed once the scene is there. */
  people: ScenePerson[];
  /** On the screen in the room. */
  topic: string;
  /** No motion of its own. */
  still: boolean;
  /** Distance of the camera. */
  dist?: number;
  /** Sways slowly from side to side. */
  orbit?: 0 | 1;
  /** The elements to place above the heads. */
  labels: () => HTMLElement[];
  /** The elements that the labels must not cover. */
  avoid: () => HTMLElement[];
  onReady: () => void;
  /** The browser took the 3D context away. */
  onFail: () => void;
};

export type DiscussionScene = { set: (change: Partial<SceneState>) => void; dispose: () => void };

declare global {
  interface Window {
    VerviqTable?: {
      /** Null when the browser cannot draw in 3D. */
      mount: (element: HTMLElement, options: SceneOptions) => DiscussionScene | null;
    };
  }
}
