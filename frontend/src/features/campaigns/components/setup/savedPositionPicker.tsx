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
import { useSavedPosition } from '../../api/hooks/useSavedPosition';
import { count, describeExperience, EMPLOYMENT_LABELS, getErrorText, getTitle, joinWords } from '../../display';
import type { SavedPosition } from '../../types';
import { OpeningDetails } from './openingDetails';
import { EditOpeningLink, OpeningsLink } from './openingLinks';
import { ProblemNotice } from './setupParts';

type SavedPositionPickerProps = {
  /** Already in the campaign. */
  usedIds: readonly string[];
  onAdd: (position: SavedPosition) => Promise<unknown>;
};

/** Inside a `Modal`. First the choice of an opening, then its details to check. The search and page belong to the pop-up, so they are not in the address. */
export function SavedPositionPicker({ usedIds, onAdd }: SavedPositionPickerProps) {
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<number>(DEFAULT_ROWS);
  const [chosen, setChosen] = useState<SavedPosition | null>(null);
  const [isChecking, setIsChecking] = useState(false);
  const positions = useSavedPositions({ search: search.trim(), is_ready: true, page, page_size: pageSize });

  if (chosen && isChecking) return <ChosenOpening opening={chosen} onBack={() => setIsChecking(false)} onAdd={onAdd} />;

  return (
    <>
      <div className="flex flex-col gap-4 pb-5">
        <TextInput
          type="search"
          label="Search by title"
          placeholder="Search openings"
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
          loadingLabel="Loading openings…"
          skeleton={Array.from({ length: 4 }, (_, index) => (
            <Skeleton key={index} className="h-16 rounded-lg" />
          ))}
        >
          {({ items, total }) =>
            items.length ? (
              <>
                <fieldset aria-busy={positions.isPlaceholderData} className="flex min-w-0 flex-col gap-2">
                  <legend className="sr-only">Openings</legend>
                  {items.map((position) => {
                    const isUsed = usedIds.includes(position.id);
                    const facts = [
                      isUsed && 'Already in this campaign',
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
                        disabled={isUsed}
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
                <p role="status">{search ? 'No opening that is ready has this title.' : 'No opening is ready yet.'}</p>
                {search && (
                  <Button type="button" variant="outline" onClick={() => setSearch('')}>
                    Clear search
                  </Button>
                )}
              </div>
            )
          }
        </AsyncContent>
        <div className="flex flex-wrap items-center gap-x-2">
          <p>Not in the list? Only openings that are finalised are shown.</p>
          <OpeningsLink />
        </div>
      </div>
      <ModalFooter>
        <ModalCancel />
        <Button type="button" disabled={!chosen} onClick={() => setIsChecking(true)}>
          Continue
        </Button>
      </ModalFooter>
    </>
  );
}

/** Tells keyboard and screen reader users that the content changed. */
const focusOnMount = (node: HTMLElement | null) => node?.focus();

type ChosenOpeningProps = {
  opening: SavedPosition;
  onBack: () => void;
  onAdd: SavedPositionPickerProps['onAdd'];
};

function ChosenOpening({ opening, onBack, onAdd }: ChosenOpeningProps) {
  const { data, error: loadError, refetch } = useSavedPosition(opening.id);
  const [isAdding, setIsAdding] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const add = async () => {
    setIsAdding(true);
    setError(null);
    try {
      await onAdd(opening);
    } catch (failure) {
      setError(failure instanceof Error ? failure : new Error('Something went wrong. Please try again.'));
    }
    setIsAdding(false);
  };

  return (
    <>
      <div className="flex flex-col gap-4 pb-5">
        <h3 ref={focusOnMount} tabIndex={-1} className="wrap-anywhere outline-none">
          {getTitle(data ?? opening)}
        </h3>
        <AsyncContent
          data={data}
          error={loadError}
          onRetry={() => void refetch()}
          loadingLabel="Loading the opening…"
          skeleton={<Skeleton className="h-64 rounded-lg" />}
        >
          {(details) => (
            <>
              <OpeningDetails opening={details} />
              {details.skills.length > 0 && (
                <p className="wrap-anywhere">
                  <strong>Skills:</strong> {joinWords(details.skills.map(({ name }) => name))}
                </p>
              )}
              <p className="text-muted-foreground">
                The campaign gets a copy of its skills, rounds and questions. To change them, edit the opening first.
              </p>
              <EditOpeningLink id={details.id} title={getTitle(details)} />
            </>
          )}
        </AsyncContent>
        {error && <ProblemNotice>{getErrorText(error)}</ProblemNotice>}
      </div>
      <ModalFooter isBusy={isAdding}>
        <Button type="button" variant="outline" disabled={isAdding} onClick={onBack}>
          Choose another
        </Button>
        <Button type="button" disabled={!data || isAdding} aria-busy={isAdding} onClick={() => void add()}>
          {isAdding ? 'Adding…' : 'Add to campaign'}
        </Button>
      </ModalFooter>
    </>
  );
}
