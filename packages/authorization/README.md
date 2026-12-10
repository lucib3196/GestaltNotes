# Authorization

Check and enforce role, ownership, and action permissions using your application's
users and resources.

Your application loads the authenticated user and resource, defines the rules,
and performs the operation after permission checks succeed.

## Installation

Requires Python 3.11+. Pydantic 2 is installed as a dependency.

Install this local package from the consuming project. From this repository's
`backend` directory:

```bash
uv add --editable ../packages/authorization
```

## Choose an API

| Need | Base class | Implement | Enforce with |
| --- | --- | --- | --- |
| Require a matching role | `RoleGate[User, Role]` | `get_roles()` | `require_roles()` |
| Require resource ownership | `OwnershipGate[User, Document]` | `check_owner()` | `require_owner()` |
| Decide permission for an action | `ResourcePolicy[User, Document, Action]` | `allows()` | `require()` |

Import these classes and their supporting types from `authorization`.

## Define your users and resources

Actors must expose a UUID `id`. Resources must be Pydantic models. Role values
can be strings or string enums; policy actions use `StrEnum`.

These sample models are reused in the examples below. Your existing application
models can be used when they satisfy these requirements.

```python
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel


class Role(StrEnum):
    EDITOR = "editor"
    ADMIN = "admin"


class User(BaseModel):
    id: UUID
    roles: list[Role]


class Document(BaseModel):
    owner_id: UUID
    content: str
```

## Require a role

Subclass `RoleGate` and implement `get_roles()` to extract the actor's role
values. The actor's roles can live in whatever structure your application uses.

```python
from collections.abc import Iterable

from authorization import RoleGate


class UserRoleGate(RoleGate[User, Role]):
    def get_roles(self, actor: User) -> Iterable[Role]:
        return actor.roles


user = User(id=uuid4(), roles=[Role.EDITOR])
role_gate = UserRoleGate()

# Either role is sufficient.
role_gate.require_roles(user, [Role.EDITOR, Role.ADMIN])

# Use a check when you need a result without raising on denial.
decision = role_gate.check_roles(user, [Role.ADMIN])
assert decision.access is False
```

For database role records, adapt them in `get_roles()`, for example by returning
`[role.name for role in actor.roles]`.

Role checks succeed when **any** actor role matches an allowed role. An actor
with no roles is denied. An empty collection of allowed roles also denies access.
Allowed roles may be supplied as a list, tuple, or set.

## Require ownership

Subclass `OwnershipGate` and implement `check_owner()`. Return an
`AccessDecision` that describes whether the actor owns the resource.

```python
from authorization import AccessDecision, OwnershipGate


class DocumentOwnershipGate(OwnershipGate[User, Document]):
    def check_owner(self, actor: User, resource: Document) -> AccessDecision:
        is_owner = actor.id == resource.owner_id
        return AccessDecision(
            access=is_owner,
            message=None if is_owner else "Document ownership required",
        )


document = Document(owner_id=user.id, content="Draft")
ownership_gate = DocumentOwnershipGate()

ownership_gate.require_owner(user, document)

other_user = User(id=uuid4(), roles=[Role.ADMIN])
assert ownership_gate.check_owner(other_user, document).access is False
```

The ownership field belongs to your model. Compare against `owner_id`, `user_id`,
or whichever field represents ownership in your application.

The ownership gate does not inspect roles. In this example, an admin who is not
the owner is denied.

## Require both a role and ownership

Run both checks before performing an operation when both conditions are required:

```python
role_gate.require_roles(user, [Role.EDITOR, Role.ADMIN])
ownership_gate.require_owner(user, document)

document.content = "Updated"
```

Each enforcement call raises immediately on denial, preventing the following
operation from running unless your application catches the exception and proceeds.
Checking whether to display an edit button does not replace enforcing permission
where the update happens.

## Handle denied access

`require_roles()` raises `RoleAccessDeniedError`. `require_owner()` raises
`AccessDeniedError` and uses the decision's message, or
`"Resource ownership required"` when no message is supplied.

```python
from authorization import AccessDeniedError, RoleAccessDeniedError


try:
    role_gate.require_roles(other_user, [Role.EDITOR, Role.ADMIN])
    ownership_gate.require_owner(other_user, document)
except RoleAccessDeniedError as exc:
    print(f"An allowed role is required: {exc.allowed_roles}")
except AccessDeniedError as exc:
    print(str(exc))
```

`RoleAccessDeniedError` inherits from `AccessDeniedError`, so catch it first when
handling role denials separately. Both inherit from Python's `PermissionError`.
Translate exceptions into your application's error responses at its boundary.

## Define action-specific rules

Use `ResourcePolicy` when permissions vary by action. Implement `allows()` and
return a boolean for each action.

This policy allows every user to view a document and allows only its owner to edit:

```python
from authorization import ResourcePolicy


class Action(StrEnum):
    VIEW = "view"
    EDIT = "edit"


class DocumentPolicy(ResourcePolicy[User, Document, Action]):
    def allows(self, actor: User, resource: Document, action: Action) -> bool:
        match action:
            case Action.VIEW:
                return True
            case Action.EDIT:
                return actor.id == resource.owner_id
            case _:
                return False


policy = DocumentPolicy()

assert policy.allows(other_user, document, Action.VIEW)
assert not policy.allows(other_user, document, Action.EDIT)

policy.require(user, document, Action.EDIT)
```

`require()` returns `None` on success and raises the built-in `PermissionError`
on denial. A policy applies only the rules in its `allows()` implementation;
call or combine gate checks there when an action also requires a role or ownership.

## Method results

| Method | Allowed | Denied |
| --- | --- | --- |
| `role_gate.check_roles(actor, allowed_roles)` | `AccessDecision(access=True)` | `AccessDecision(access=False)` |
| `role_gate.require_roles(actor, allowed_roles)` | Allowed `AccessDecision` | Raises `RoleAccessDeniedError` |
| `ownership_gate.check_owner(actor, resource)` | `AccessDecision(access=True)` | `AccessDecision(access=False)` |
| `ownership_gate.require_owner(actor, resource)` | Allowed `AccessDecision` | Raises `AccessDeniedError` |
| `policy.allows(actor, resource, action)` | `True` | `False` |
| `policy.require(actor, resource, action)` | `None` | Raises `PermissionError` |

An `AccessDecision` exposes `access: bool` and `message: str | None`.
Inspect `decision.access` when branching on a gate result.

## Existing gate APIs

`AccessGate` and `OwnershipAccessGate` remain available for existing callers,
including their `require_access()` and `require_ownership()` methods. Existing
imports of `AccessDecision` from `authorization.service` also continue to work.

Use `RoleGate` and `OwnershipGate` for new role and ownership checks. Their type
arguments put the actor first: `RoleGate[User, Role]` and
`OwnershipGate[User, Document]`. The existing combined gates retain their original
argument order: `[Role, Resource, Actor]`.
