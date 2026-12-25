import type { IllustrationName } from '@/components/illustration';
import type { PanelTone } from '@/components/panel';

import type { JobFieldCode } from './types';

/** How each field looks. The names come from the API. */
export const fieldDisplay: Record<JobFieldCode, { illustration: IllustrationName; tone: PanelTone }> = {
  it: { illustration: 'field-it', tone: 'mint' },
  management: { illustration: 'field-management', tone: 'sun' },
  law: { illustration: 'field-law', tone: 'mint' },
  commerce: { illustration: 'field-commerce', tone: 'coral' },
  marketing: { illustration: 'field-marketing', tone: 'sun' },
  design: { illustration: 'field-design', tone: 'coral' },
  engineering: { illustration: 'field-engineering', tone: 'mint' },
  education: { illustration: 'field-education', tone: 'sun' },
  healthcare: { illustration: 'field-healthcare', tone: 'coral' },
};
