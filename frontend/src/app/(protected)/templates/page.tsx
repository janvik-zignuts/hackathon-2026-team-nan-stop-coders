import type { Metadata } from 'next';

import { TemplateSection } from '@/features/templates/components/templateSection';

export const metadata: Metadata = { title: 'Templates' };

export default function TemplatesPage() {
  return <TemplateSection />;
}
