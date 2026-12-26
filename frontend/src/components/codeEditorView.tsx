'use client';

import { closeBrackets, closeBracketsKeymap } from '@codemirror/autocomplete';
import { defaultKeymap, history, historyKeymap, indentMore } from '@codemirror/commands';
import { cpp } from '@codemirror/lang-cpp';
import { css } from '@codemirror/lang-css';
import { html } from '@codemirror/lang-html';
import { java } from '@codemirror/lang-java';
import { javascript } from '@codemirror/lang-javascript';
import { json } from '@codemirror/lang-json';
import { python } from '@codemirror/lang-python';
import { bracketMatching, HighlightStyle, indentOnInput, indentUnit, syntaxHighlighting } from '@codemirror/language';
import { Annotation, Compartment, EditorState, Prec, type Extension } from '@codemirror/state';
import { drawSelection, EditorView, highlightActiveLine, keymap, lineNumbers } from '@codemirror/view';
import { tags } from '@lezer/highlight';
import { useEffect, useEffectEvent, useId, useLayoutEffect, useRef, useState } from 'react';

import { EditorButton } from '@/components/editorButton';
import { cn } from '@/lib/utils';

import type { CodeEditorProps, CodeSyntax } from './codeEditor';

const FOUR_SPACES = indentUnit.of('    ');
const SYNTAXES: Record<CodeSyntax, () => Extension> = {
  python: () => [python(), FOUR_SPACES],
  javascript: () => javascript({ jsx: true }),
  typescript: () => javascript({ jsx: true, typescript: true }),
  java: () => [java(), FOUR_SPACES],
  cpp: () => [cpp(), FOUR_SPACES],
  css: () => css(),
  html: () => html(),
  json: () => json(),
  text: () => [],
};

/** Hard to reach on the keyboard of a phone. */
const SYMBOLS = ['(', ')', '{', '}', '[', ']', '=', ';', '<', '>'];

const SELECTION = { backgroundColor: 'color-mix(in srgb, var(--secondary) 30%, transparent)' };
const theme = EditorView.theme(
  {
    '&': { height: '100%', fontSize: '0.9375rem', color: 'var(--primary-foreground)', backgroundColor: 'var(--code)' },
    '&.cm-focused': { outline: 'none' },
    '.cm-scroller': { fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace', lineHeight: '1.5rem' },
    '.cm-content': { padding: '1rem 0', caretColor: 'var(--sun)' },
    '.cm-line': { padding: '0 1.5rem 0 0.25rem' },
    '.cm-gutters': { backgroundColor: 'var(--code)', color: 'var(--code-line)', border: 'none' },
    '.cm-lineNumbers .cm-gutterElement': { minWidth: '2.5rem', padding: '0 0.75rem 0 0.5rem' },
    '.cm-activeLine': { backgroundColor: 'color-mix(in srgb, var(--secondary) 7%, transparent)' },
    '.cm-cursor, .cm-dropCursor': { borderLeftColor: 'var(--sun)', borderLeftWidth: '2px' },
    '.cm-selectionBackground, .cm-content ::selection': SELECTION,
    '&.cm-focused > .cm-scroller > .cm-selectionLayer .cm-selectionBackground': SELECTION,
    '&.cm-focused .cm-matchingBracket': {
      backgroundColor: 'transparent',
      outline: '1px solid var(--code-line)',
    },
  },
  { dark: true },
);

const highlighting = syntaxHighlighting(
  HighlightStyle.define([
    { tag: [tags.keyword, tags.operatorKeyword, tags.modifier, tags.null, tags.bool], color: 'var(--code-keyword)' },
    { tag: [tags.string, tags.number, tags.regexp, tags.attributeValue], color: 'var(--code-string)' },
    {
      tag: [tags.function(tags.variableName), tags.function(tags.propertyName), tags.tagName, tags.className],
      color: 'var(--code-function)',
    },
    { tag: tags.comment, color: 'var(--code-comment)' },
  ]),
);

/** Handled here, so the editor itself does nothing with them. They still go on to the document. */
const clipboardOff = Prec.highest(
  EditorView.domEventHandlers({ copy: () => true, cut: () => true, paste: () => true, drop: () => true }),
);

/** Marks a change that came from the parent, not from typing. */
const fromParent = Annotation.define<boolean>();
/** The editor always uses `\n`. */
const withPlainBreaks = (text: string) => text.replace(/\r\n?/g, '\n');

/** Use `CodeEditor`, which loads this when it is needed. */
export function CodeEditorView({
  label,
  value,
  onChange,
  syntax,
  maxLength,
  isReadOnly = false,
  isClipboardOff = false,
  onRun,
  toolbar,
  className,
}: CodeEditorProps) {
  const id = useId();
  const host = useRef<HTMLDivElement>(null);
  const editor = useRef<EditorView>(null);
  const [settings] = useState(() => new Compartment());

  const change = useEffectEvent(onChange);
  const run = useEffectEvent(() => onRun?.());
  const makeSettings = () => [
    SYNTAXES[syntax](),
    EditorState.readOnly.of(isReadOnly),
    EditorView.contentAttributes.of({ 'aria-label': label, 'aria-describedby': `${id}-keys` }),
    isClipboardOff ? clipboardOff : [],
    maxLength === undefined ? [] : EditorState.changeFilter.of(({ newDoc }) => newDoc.length <= maxLength),
  ];
  const firstState = useEffectEvent(() =>
    EditorState.create({
      doc: value,
      extensions: [
        lineNumbers(),
        history(),
        drawSelection(),
        indentOnInput(),
        bracketMatching(),
        closeBrackets(),
        highlightActiveLine(),
        theme,
        highlighting,
        Prec.highest(
          keymap.of([
            {
              key: 'Mod-Enter',
              run: () => {
                run();
                return true;
              },
            },
          ]),
        ),
        // Tab is not here on purpose: it leaves the editor, so that nobody gets stuck in it.
        keymap.of([...closeBracketsKeymap, ...defaultKeymap, ...historyKeymap]),
        EditorView.updateListener.of(({ docChanged, state, transactions }) => {
          if (docChanged && !transactions.some((transaction) => transaction.annotation(fromParent))) {
            change(state.doc.toString());
          }
        }),
        settings.of(makeSettings()),
      ],
    }),
  );

  useEffect(() => {
    if (!host.current) return;
    const view = new EditorView({ state: firstState(), parent: host.current });
    editor.current = view;
    return () => {
      editor.current = null;
      view.destroy();
    };
  }, []);

  const applySettings = useEffectEvent(() =>
    editor.current?.dispatch({ effects: settings.reconfigure(makeSettings()) }),
  );
  useEffect(() => {
    applySettings();
  }, [syntax, isReadOnly, isClipboardOff, label, maxLength]);

  // Before the browser takes the next key: later, an older value could replace what was typed in the meantime.
  useLayoutEffect(() => {
    const view = editor.current;
    const next = withPlainBreaks(value);
    if (!view || next === view.state.doc.toString()) return;
    view.dispatch({
      changes: { from: 0, to: view.state.doc.length, insert: next },
      annotations: fromParent.of(true),
      filter: false,
    });
  }, [value]);

  const insert = (text: string) => {
    const view = editor.current;
    if (!view || isReadOnly) return;
    view.dispatch(view.state.replaceSelection(text), { userEvent: 'input.type' });
    view.focus();
  };

  return (
    <div className={cn('flex min-w-0 flex-col overflow-hidden rounded-xl bg-code text-primary-foreground', className)}>
      {toolbar && (
        <div className="flex min-h-13 flex-wrap items-center justify-between gap-x-4 gap-y-2 bg-code-header px-3 py-2 panel:px-5">
          {toolbar}
        </div>
      )}
      <div
        ref={host}
        className="h-96 min-h-80 min-w-0 flex-1 rounded-sm scheme-dark -outline-offset-3 outline-sun focus-within:outline-3"
      />
      <div
        role="group"
        aria-label="Insert a symbol"
        className="grid grid-cols-6 gap-1.5 bg-code-header p-3 panel:hidden"
      >
        <EditorButton
          className="col-span-2 min-h-11 px-1"
          disabled={isReadOnly}
          // Keeps the focus, and with it the phone's keyboard, in the editor.
          onMouseDown={(event) => event.preventDefault()}
          onClick={() => editor.current && indentMore(editor.current)}
        >
          Indent
        </EditorButton>
        {SYMBOLS.map((symbol) => (
          <EditorButton
            key={symbol}
            className="min-h-11 px-1 font-mono"
            disabled={isReadOnly}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => insert(symbol)}
          >
            {symbol}
          </EditorButton>
        ))}
      </div>
      <p id={`${id}-keys`} className="bg-code-header px-5 py-3 text-sm max-panel:sr-only">
        Ctrl + ] to indent. {onRun && 'Ctrl + Enter to run. '}Tab leaves the editor.
      </p>
    </div>
  );
}
