import { SearchIcon } from 'lucide-react';

import { TextInput, type TextInputProps } from '@/components/textInput';
import { cn } from '@/lib/utils';

type SearchInputProps = Omit<TextInputProps, 'type' | 'startIcon' | 'endAction' | 'value' | 'onValueChange'> & {
  /** Says what is searched, such as "Search openings". The label says by what, such as "Search by title". */
  placeholder: string;
  value: string;
  /** Called once typing pauses, so the value can go straight to the URL and the request. */
  onValueChange: (value: string) => void;
};

/** The one search field of the app: icon, clear button, pause before searching, and the API's length limit. */
export const SearchInput = ({ containerClassName, ...props }: SearchInputProps) => (
  <TextInput
    autoComplete="off"
    maxLength={200}
    debounceMs={300}
    {...props}
    type="search"
    startIcon={<SearchIcon />}
    containerClassName={cn('max-w-105 min-w-0', containerClassName)}
  />
);
