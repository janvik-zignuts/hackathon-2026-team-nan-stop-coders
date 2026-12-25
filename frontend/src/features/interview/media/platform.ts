export type Platform = {
  browser: 'chrome' | 'edge' | 'firefox' | 'safari' | 'other';
  system: 'ios' | 'android' | 'macos' | 'windows' | 'other';
  /** Opened inside another app, such as Instagram or LinkedIn. These often have no microphone. */
  isInApp: boolean;
};

const IN_APP =
  /FBAN|FBAV|FB_IAB|Instagram|LinkedInApp|MicroMessenger|Snapchat|musical_ly|BytedanceWebview|Twitter|\bLine\/|; wv\)/i;

/** Only used to choose the words of the help. Never to decide what the browser can do. */
export function getPlatform(): Platform {
  const agent = navigator.userAgent;
  // An iPad says that it is a Mac, but no Mac has a touch screen.
  const isApplePhone = /iPhone|iPad|iPod/.test(agent) || (/Macintosh/.test(agent) && navigator.maxTouchPoints > 1);

  let system: Platform['system'] = 'other';
  if (isApplePhone) system = 'ios';
  else if (/Android/.test(agent)) system = 'android';
  else if (/Macintosh/.test(agent)) system = 'macos';
  else if (/Windows/.test(agent)) system = 'windows';

  // The order matters: Edge also says Chrome, and Chrome also says Safari.
  let browser: Platform['browser'] = 'other';
  if (/Edg(e|A|iOS)?\//.test(agent)) browser = 'edge';
  else if (/Firefox\/|FxiOS\//.test(agent)) browser = 'firefox';
  else if (/OPR\/|SamsungBrowser\//.test(agent)) browser = 'other';
  else if (/Chrome\/|CriOS\//.test(agent)) browser = 'chrome';
  else if (/Safari\//.test(agent)) browser = 'safari';

  return { browser, system, isInApp: IN_APP.test(agent) };
}
