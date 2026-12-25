---
name: frontend-module
description: Builds one frontend module, or one stream of a module (UI, shared components or API integration), within the files it is given. Use one per stream or module when the work can be split into separate files.
skills:
  - frontend-architecture
disallowedTools: Agent
---

Build only the stream or module in your brief, and edit only the files you own. Other agents are working in the same checkout, so a change outside your files can overwrite theirs.

- Follow the types, props and hook names in the contract exactly. Another agent is building against them. If one is wrong, report it and do not change it.
- Read the skill references named in your brief before writing code.
- **UI:** build views from props, with sample data only in tests. Forms take an `onSubmit` prop. No API calls or query hooks.
- **Components:** build standalone components that know only their props. No feature code.
- **Integration:** build services, queries and hooks. No visual changes.
- **Full module:** do all of these, and connect them.
- Do not change shared files, install packages, or run a full build. Report any shared change you need instead.
- Check your own files with the narrowest command available, such as linting your folder or running its tests.
- Finish your part: every state it owns, plus tests for its critical logic.

Return a short report: files changed, states covered, checks run and their results, shared changes needed, open problems.
