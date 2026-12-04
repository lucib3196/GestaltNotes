---
name: react-feature-structure
description: Design, review, or refactor React feature structure as responsibilities grow. Use for feature boundaries, hook placement, shared modules, and choosing local state, reducers, context, or Zustand.
---

# React feature structure

Recommend the smallest structure that makes ownership, dependencies,
and change locations clear. Treat the examples below as illustrations,
not mandatory layouts or a progression every feature must follow.

## Assess before proposing changes

Inspect the feature, its callers, neighboring conventions, and existing
state and API infrastructure.

Identify:
- The user-facing capability and its responsibilities.
- Who reads and writes each piece of state.
- Whether state belongs to a component, feature instance, URL,
  server, or application session.
- Concrete friction: duplicated logic, mixed responsibilities,
  unrelated consumers, difficult lifecycle management, or coupling.

Do not classify size by line count alone. A large component can need
extraction without needing a store or multiple architectural layers.

Preserve working project conventions unless a change addresses a
specific problem. Avoid unrelated renames or broad migrations.

## Small feature: keep related code close

Example: one form with a straightforward submit action.

    features/feedback/
      FeedbackForm.tsx
      submitFeedback.ts

- Keep input state and simple event handlers in the component.
- Keep small private components and types in the same file when clear.
- Extract pure validation or transformations when independently useful.
- Reuse existing API infrastructure; do not add an API layer merely
  to match this example.
- Do not create hooks/, state/, or types/ folders with no clear purpose.

Grow when independently changing UI sections or meaningful stateful
workflows make the current ownership difficult to follow.

## Medium feature: separate meaningful responsibilities

Example: question editing with validation, preview, and saving.

    features/question-editor/
      QuestionEditor.tsx
      components/
        QuestionFields.tsx
        QuestionPreview.tsx
      hooks/
        useQuestionDraft.ts
      model/
        questionDraft.ts
      api/
        saveQuestion.ts

- The feature entry composes UI and coordinates the workflow.
- Components receive the data and actions they need.
- Hooks own cohesive React behavior and lifecycle.
- Model modules contain domain types and pure rules.
- API modules handle transport using existing project infrastructure.
- Create only the modules the feature actually needs.

A reducer can coordinate related draft transitions without introducing
Zustand. A medium feature can still own all state in its entry component.

## Large feature: divide by capability and ownership

Example: an editor workspace with editing, preview, and publishing.

    features/question-workspace/
      QuestionWorkspace.tsx
      editor/
        QuestionEditor.tsx
        useAutosave.ts
      preview/
        QuestionPreview.tsx
      publishing/
        PublishPanel.tsx
        usePublishQuestion.ts
      model/
        question.ts
      state/
        createQuestionWorkspaceStore.ts
        QuestionWorkspaceProvider.tsx
        useQuestionWorkspaceStore.ts

- Group substantial subfeatures by capability instead of expanding
  one enormous components/ or hooks/ directory.
- Give each module a clear responsibility and dependency direction.
- Keep coordinated client state in state/ only when justified.
- Keep local interaction state within its owning component.
- Expose deliberate feature entry points to outside consumers.
  Do not create barrel files for every directory.
- Compose collaborating features at an appropriate parent boundary.
  Avoid circular imports and imports into another feature's internals.

The store shown here is optional. Feature size does not require Zustand.

## Decide where hooks belong

Extract a custom hook when it encapsulates a coherent React workflow,
subscription, lifecycle, or state transition process. Reuse is a useful
reason, but a complex single-consumer workflow can also justify one.

- One component's private behavior: colocate beside that component.
- Domain-specific behavior used within a feature: feature-local hooks/.
- Behavior supporting one subfeature: keep inside that subfeature.
- Domain-independent behavior with actual cross-feature consumers:
  consider src/hooks/.

A hook does not become shared infrastructure merely because two
components use it. Domain ownership matters more than consumer count.

Custom hooks share logic, not automatically the same state instance.
Repeated calls to a hook wrapping useState create independent state.

Keep pure calculations in ordinary functions. Avoid generic lifecycle
wrappers and giant hooks that merely hide an entire component's logic.

## Choose state by ownership

| Situation | Starting choice |
|-----------|-----------------|
| One component owns an interaction | useState |
| Related transitions need explicit rules | useReducer |
| Nearby components coordinate | Lift state to their common owner |
| A subtree needs shared dependencies or state | Context, optionally with a reducer |
| Distant consumers need coordinated client state and selective subscriptions | Consider Zustand |
| State must survive links, refresh, or browser navigation | URL/router |
| Data is owned by the backend | Existing server-data infrastructure |

These are alternatives, not a mandatory migration ladder.

Do not duplicate derived values in state. Identify one authoritative
owner for each value. Distinguish a server record from an intentionally
editable client draft.

Context distributes a value; it does not by itself provide selective
subscriptions or persistent state.

## When Zustand is justified

Consider a store when there is demonstrated coordination friction:
- Multiple branches read and update the same client workflow.
- Prop forwarding substantially obscures component responsibilities.
- Consumers need subscriptions to separate portions of changing state.
- Client state needs a deliberate lifetime beyond one component.

Before migrating, explain:
- What current problem the store solves.
- Why lifting state, a reducer, or context is insufficient or awkward.
- Whether the store is feature-scoped or application-wide.
- When it initializes, resets, and is disposed.

A store file inside a feature is not automatically instance-scoped.
A module-level store is shared by its importers.

For independent editors or workspaces, consider a store factory with
a provider that creates one stable store per mounted instance.
Account for route or entity changes and avoid recreating the store
on every render.

Use focused selectors and domain actions. Split a store into slices
only when its responsibilities justify separate modules.
Avoid subscribing every component to the entire store.

Do not move every input, hover flag, or fetched record into Zustand.
Zustand does not automatically supply caching, invalidation,
request deduplication, or persistence.

Persist only intentionally selected state, with a reset and migration
strategy where needed. Clear account-scoped state on account changes.

## Promote shared code carefully

Move code into shared locations when it has multiple real consumers
and a stable responsibility independent of its original feature.

- Generic UI primitives belong in shared components.
- Domain rules remain with their owning domain.
- Shared modules should not import feature internals.
- Avoid catch-all utils, hooks, and stores modules.

## Deliver a concrete recommendation

Show:
1. Current ownership and the specific friction.
2. The proposed file tree, including only needed files.
3. Which state remains local and which moves, with reasons.
4. Hook and module boundaries.
5. A staged migration and behavior-focused verification.

Explain tradeoffs and what evidence would justify another structural
change later. Do not present personal folder preferences as React rules.

Before editing files, show proposed code changes and wait for acceptance,
as required by this project's review instructions.
