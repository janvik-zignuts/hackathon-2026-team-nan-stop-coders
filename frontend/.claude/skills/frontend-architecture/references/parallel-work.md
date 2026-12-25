# Parallel work

Work out what the developer asked for, split it into streams with separate files, and run the streams together. Do this automatically; the developer does not need to mention agents. The time then depends on the slowest stream, so a bad split costs more than it saves.

## 1. Identify the work

Read the whole prompt and mark each stream it needs. The words are hints; decide by the files that must change.

| Stream | The prompt mentions | Owns |
|---|---|---|
| **UI** | Screen, page, layout, design, form, table, responsive | `features/<name>/components/*View.tsx`, step and form components |
| **Components** | Reusable, common, shared, design system, or a UI part used twice | Named new files in `components/` |
| **Integration** | API, endpoint, connect, data, save, filter, search, URL | `features/<name>/api/` and the feature's filter hook |
| **Tests** | Test, coverage, bug proof | Test files not owned by another stream |

"Build the orders module" with no detail means UI, Components if something is reusable, and Integration. "Make this page look better" is UI only: do not touch the API. "Connect this screen to the API" is Integration only: keep the look.

## 2. Choose the split

| Request | Split |
|---|---|
| Small fix, or one stream | None. Work directly |
| One small module: one screen, about six files or fewer | None. One agent starting cold is slower than you |
| **One large module** with UI and integration | **By stream:** UI, Components, Integration |
| **Several modules** with separate files | **By module:** one agent each, doing all its streams |
| Several modules that need the same new component | One Components agent beside the module agents, after its props are agreed |
| One large module and one small one | By stream for the large one, one agent for the small one |
| Work that needs another part's result | In order; run the rest in parallel |
| Several parts editing the same files | One agent for all of them |

Use up to four agents at once. Group small streams, or start the next as one finishes. Do not split each of several modules by stream as well.

## 3. Agree the contract first

Streams can run together only if they meet at a fixed line. Before starting agents, write these yourself. Keep it short; no screens or requests yet:

- **Types:** `types.ts` from the API schema.
- **Inputs:** `schema.ts` for forms and `searchParams.ts` for filters. UI and Integration both need them.
- **View props:** what each view receives and calls back. A form view takes `onSubmit`, which returns the request's promise.
- **Component props:** the props of each new shared component.
- **Hook names:** what integration will export, such as `useItems(filters)`.
- **Shared setup:** routes, tokens and packages.

```ts
// The line between UI and Integration, written before either starts
export type ItemListViewProps = Pick<
  DataListProps<Item>, "items" | "isPending" | "isRefreshing" | "error" | "onRetry"
> & { onResetFilters: () => void };
```

UI builds against the props with sample data. Integration builds the hooks against the API types. Neither waits for the other.

If the endpoint is not agreed, do not invent it. Build UI and Components, and report that Integration is blocked.

## 4. Start the agents

Start all of them in one message, using the `frontend-module` agent. If it does not exist, use a general agent and tell it to load this skill. Agents do not see this conversation, so each brief carries everything:

```text
Stream: UI | Components | Integration | Full module
Outcome: <what the user can do when this is finished>
You own: <exact files or folders>
Do not edit: anything else
Contract: <types, props and hook names, with their file paths>
Shared code to use: <components, hooks, paths>
Read: <references from the table below>
Done when: <acceptance criteria for this stream>
```

| Stream | References to read | Done when |
|---|---|---|
| UI | components, ui-accessibility, forms if needed | Every state renders from props; works at 320 px and by keyboard |
| Components | components, ui-accessibility | Props match the contract; no feature code; tests pass |
| Integration | data-fetching, url-state, auth-security if needed | Hooks return typed data; errors are mapped; services and filters are tested |
| Full module | Those for its streams | The module works from page to API |

## 5. Join and verify

1. Read each report and its diff.
2. Write the connecting section yourself. It is short: hooks in, props out.
3. Make shared changes the agents asked for: navigation, `providers.tsx`, `package.json`, the lockfile.
4. Remove sample data from the page.
5. Run type check, lint, tests and build once, together.
6. Report per stream or module: what was built, what was checked, what is unfinished.

## Example

Prompt: "Create the orders module: list with filters, detail page, create form, and connect it to the API."

| Step | Work |
|---|---|
| You | `types.ts`, `schema.ts`, `searchParams.ts`, view props, routes, hook names |
| Agent 1, UI | `orderListView`, `orderDetailView`, `newOrderFormView` |
| Agent 2, Components | `dataList`, `badge`, if they do not exist yet |
| Agent 3, Integration | `ordersService`, `ordersQueries`, query and mutation hooks, filter hook, tests |
| You | `orderListSection`, `orderDetailSection`, `newOrderFormSection`, pages, final checks |

## Avoid

- Starting agents before the props and types exist. They will each invent their own.
- Two agents owning the same file, or installing packages at the same time.
- A full build in each agent. They share one `.next` folder and would block each other.
- Separate git worktrees by default. They start from the default branch, so uncommitted shared code is missing. Use them only for work that must overlap, after committing the shared part.
- Waiting for permission prompts. If agents keep stopping, suggest pre-approving type check, lint and test commands in the project settings.
