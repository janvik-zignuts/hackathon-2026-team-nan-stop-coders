'use client';

import { toast } from 'sonner';

import { AsyncContent } from '@/components/asyncContent';
import { PageHeader } from '@/components/pageHeader';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useCreateDiscussion } from '../api/hooks/useCreateDiscussion';
import { useDiscussionSetup } from '../api/hooks/useDiscussionSetup';
import { useSuggestTopics } from '../api/hooks/useSuggestTopics';
import { MAX_PEOPLE, MIN_PEOPLE } from '../schema';
import { DiscussionForm } from './discussionForm';
import { DiscussionReadyView } from './discussionReadyView';

async function copyLink(url: string) {
  try {
    await navigator.clipboard.writeText(url);
    toast.success('Link copied.');
  } catch {
    toast.error('Could not copy. Select the link and copy it.');
  }
}

export function DiscussionSetupSection() {
  const { data, error, refetch } = useDiscussionSetup();
  const suggestTopics = useSuggestTopics();
  const createDiscussion = useCreateDiscussion();
  const { can } = usePermissions();

  return (
    <>
      <PageHeader
        title="Set up a group discussion"
        description={`${MIN_PEOPLE} to ${MAX_PEOPLE} people join by link, each on their own device.`}
      />
      {createDiscussion.data ? (
        <DiscussionReadyView
          url={createDiscussion.data.url}
          onCopy={() => void copyLink(createDiscussion.data.url)}
          onStartOver={createDiscussion.reset}
        />
      ) : (
        <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading the setup…">
          {(setup) => (
            <DiscussionForm
              setup={setup}
              canCreate={can('group_discussions.create')}
              isSuggesting={suggestTopics.isPending}
              onSuggestTopics={() =>
                suggestTopics.mutate(undefined, {
                  onSuccess: (topics) =>
                    toast.info(
                      topics.length
                        ? `${topics.length} new ${topics.length === 1 ? 'topic' : 'topics'} added to the list.`
                        : 'No more topics to suggest right now.',
                    ),
                  onError: (mutationError) => toast.error(mutationError.message),
                })
              }
              onSubmit={async (input) => {
                const { url } = await createDiscussion.mutateAsync(input);
                await copyLink(url);
              }}
            />
          )}
        </AsyncContent>
      )}
    </>
  );
}
