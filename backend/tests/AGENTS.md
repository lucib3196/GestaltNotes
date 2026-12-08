# Testing Guidelines

These instructions apply to all tests under `backend/tests/`.

Choose the test level based on the behavior being verified.

## Unit Tests — `unit/`

Unit tests verify one responsibility of an isolated service, class,
or function at a time.

- Use the real implementation of the component being tested.
- Keep inputs and expected outcomes explicit.
- Mock dependencies only when needed to maintain isolation, such as
  external API calls or injected services.
- Do not mock the behavior the test is supposed to verify.
- Prefer assertions about returned values, state changes, and errors.
  Assert dependency calls when those interactions are part of the contract.
- Cover meaningful success cases, edge cases, and failure cases.

Base classes need focused coverage of their shared behavior and contracts.
When a base class cannot be instantiated directly, use a minimal concrete
subclass to exercise its implemented behavior.

Keep tests of shared base behavior separate from tests of concrete
implementations. Verify polymorphism and composed behavior through
integration tests.

## Integration Tests — `integration/`

Integration tests verify that real components work together correctly.

- Compose actual implementations of the collaborating components.
- Exercise interactions such as a service calling a repository or a
  concrete implementation fulfilling a shared interface.
- Use an isolated test database when persistence is part of the behavior.
- Do not replace the collaboration being tested with mocks.
- Substitute external dependencies outside the integration's scope only
  when necessary, and make that boundary clear.
- Assert observable results across component boundaries, including
  persisted state and error propagation where relevant.

For polymorphism, verify that concrete implementations satisfy the
contract expected by their consumers. For composition, verify that
the assembled components produce the intended behavior.

## End-to-End Tests — `end2end/`

End-to-end tests verify application behavior through HTTP endpoints,
reflecting how clients use the backend.

- Send requests through the application's HTTP test client.
- Exercise routing, request validation, dependency resolution, services,
  repositories, and response serialization for the workflow under test.
- Keep the application components involved in the workflow real.
- Use isolated test infrastructure. Override external boundaries such as
  identity providers or third-party APIs when necessary for determinism.
- Assert the HTTP status and response data required by the client:
  structure, field values, types, and error responses as applicable.
- Cover authentication, authorization, invalid requests, and missing
  resources where relevant.
- For operations that change state, verify the result through a subsequent
  request when practical. Inspect persistence when additional evidence
  is needed.

Calling a route function directly does not verify an HTTP workflow.
An endpoint test with its application services mocked is not sufficient
end-to-end coverage.

## Shared Practices

- Give each test a clear behavioral purpose and descriptive name.
- Arrange inputs, perform the action, and assert the expected outcome.
- Keep tests independent and clean up resources they create.
- Reuse fixtures when they clarify setup; keep relevant inputs visible.
- Avoid uncontrolled network calls and dependencies on production data.
- Place tests according to what they actually exercise.
- Avoid duplicating every case across all three levels. Use unit tests
  for focused logic, integration tests for collaboration, and end-to-end
  tests for client-visible HTTP behavior.
