'use client';

import { SearchIcon } from 'lucide-react';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { OptionCard } from '@/components/optionCard';
import { PageControls } from '@/components/pageControls';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { DEFAULT_ROWS } from '@/lib/pagination';

import { useSavedPositions } from '../../api/hooks/useSavedPositions';
import { count, describeExperience, EMPLOYMENT_LABELS, getErrorText, getTitle } from '../../display';
import type { SavedPosition } from '../../types';
import { ProblemNotice } from './setupParts';

type SavedPositionPickerProps = {
  /** Already in the campaign. */
  usedIds: readonly string[];
  onAdd: (position: SavedPosition) => Promise<unknown>;
};

/** Inside a `Modal`. The search and page belong to the pop-up, so they are not in the address. */
export function SavedPositionPicker({ usedIds, onAdd }: SavedPositionPickerProps) {
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<number>(DEFAULT_ROWS);
  const [chosen, setChosen] = useState<SavedPosition | null>(null);
  const [isAdding, setIsAdding] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const positions = useSavedPositions({ search: search.trim(), page, page_size: pageSize });

  const add = async () => {
    if (!chosen) return;
    setIsAdding(true);
    setError(null);
    try {
      await onAdd(chosen);
    } catch (failure) {
      setError(failure instanceof Error ? failure : new Error('Something went wrong. Please try again.'));
    }
    setIsAdding(false);
  };

  /** Why it cannot be added, or undefined. */
  const getProblem = ({ id, status }: SavedPosition) => {
    if (usedIds.includes(id)) return 'Already in this campaign';
    return status === 'closed' ? 'Closed' : undefined;
  };

  return (
    <>
      <div className="flex flex-col gap-4 pb-5">
        <TextInput
          type="search"
          label="Search by title"
          placeholder="Search positions"
          startIcon={<SearchIcon />}
          maxLength={200}
          value={search}
          debounceMs={300}
          onValueChange={(value) => {
            setSearch(value);
            setPage(1);
          }}
        />
        <AsyncContent
          data={positions.data}
          error={positions.error}
          onRetry={() => void positions.refetch()}
          loadingLabel="Loading positions…"
          skeleton={Array.from({ length: 4 }, (_, index) => (
            <Skeleton key={index} className="h-16 rounded-lg" />
          ))}
        >
          {({ items, total }) =>
            items.length ? (
              <>
                <fieldset
                  disabled={isAdding}
                  aria-busy={positions.isPlaceholderData}
                  className="flex min-w-0 flex-col gap-2"
                >
                  <legend className="sr-only">Positions</legend>
                  {items.map((position) => {
                    const problem = getProblem(position);
                    const facts = [
                      problem,
                      position.department,
                      position.employment_type && EMPLOYMENT_LABELS[position.employment_type],
                      describeExperience(position.experience_min, position.experience_max),
                      count(position.openings, 'opening'),
                    ];
                    return (
                      <OptionCard
                        key={position.id}
                        type="radio"
                        name="saved-position"
                        checked={chosen?.id === position.id}
                        disabled={!!problem}
                        onChange={() => setChosen(position)}
                        description={facts.filter(Boolean).join(' · ')}
                      >
                        <span className="wrap-anywhere">{getTitle(position)}</span>
                      </OptionCard>
                    );
                  })}
                </fieldset>
                <PageControls
                  page={page}
                  pageSize={pageSize}
                  total={total}
                  onPageChange={setPage}
                  onPageSizeChange={(size) => {
                    setPageSize(size);
                    setPage(1);
                  }}
                />
              </>
            ) : (
              <div className="flex flex-col items-start gap-3">
                <p role="status">
                  {search
                    ? 'No position has this title.'
                    : 'Your organisation has no positions yet. Add a new one instead.'}
                </p>
                {search && (
                  <Button type="button" variant="outline" onClick={() => setSearch('')}>
                    Clear search
                  </Button>
                )}
              </div>
            )
          }
        </AsyncContent>
        {error && <ProblemNotice>{getErrorText(error)}</ProblemNotice>}
      </div>
      <ModalFooter isBusy={isAdding}>
        <ModalCancel />
        <Button type="button" disabled={!chosen || isAdding} aria-busy={isAdding} onClick={() => void add()}>
          {isAdding ? 'Adding…' : 'Add position'}
        </Button>
      </ModalFooter>
    </>
  );
}
