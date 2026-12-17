---
name: typescript-engineering
description: Write production TypeScript - strict config, discriminated unions, branded IDs, runtime validation, async safety, and tooling gates.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: typescript
    version: 0.1.0
    maturity: reviewed
    language: typescript
    tags: [typescript, types, strict-mode, validation, generics, eslint, testing]
    last_reviewed: "2026-12-16"
    references:
      - https://www.typescriptlang.org/docs/handbook/intro.html
      - https://www.typescriptlang.org/tsconfig/
      - https://typescript-eslint.io/rules/
---

# TypeScript Engineering

## Mission and Scope

Write TypeScript whose types describe reality at the boundary and narrow it inside: strict compiler settings, discriminated unions for state, branded IDs, `unknown` for external data with runtime validation, async code that cannot leak promises, and a toolchain that enforces it.

Covers application and library TypeScript. Go has its own skills; JavaScript runtime details are covered here where they affect TS.

## When to Use

Use when:

- Starting a TS project or reviewing `tsconfig`/lint configuration.
- Modelling domain state or API boundaries.
- Debugging type errors that seem to lie (`any`, assertions, `undefined`).
- Reviewing async code, generics, or a library's public API.

When not to use:

- Pure JavaScript with no types (still useful, but JSDoc-checked JS differs).
- Runtime performance questions - profile JavaScript, then decide.

## Required Inputs

- Runtime and version (Node, Deno, Bun, browser), bundler, module system (ESM/CJS).
- TypeScript version (features differ).
- Existing `tsconfig.json` and lint config.
- Where external data enters: HTTP, JSON files, env vars, third-party SDKs.

## Workflow

### 1. Configure strictness first

```json
{
  "compilerOptions": {
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "exactOptionalPropertyTypes": true,
    "noImplicitOverride": true,
    "noFallthroughCasesInSwitch": true,
    "useUnknownInCatchVariables": true,
    "verbatimModuleSyntax": true,
    "moduleResolution": "bundler",
    "target": "ES2022",
    "noEmit": true
  }
}
```

Run `tsc --noEmit` in CI. A type checker that is optional is a type checker that is ignored.

### 2. Model the domain with types that make invalid states unrepresentable

- Discriminated unions for state machines (no `{ status: string; error?: string }` soup).
- Branded types for identifiers (`UserId` cannot be passed where `OrderId` is expected).
- `readonly` for values that must not be mutated.
- `satisfies` to validate while preserving inference.
- Exhaustive switches with `never` to fail compilation when a case is added.

This example compiles under `--strict` (verified in the repository's validation):

```ts
export type UserId = string & { readonly __brand: "UserId" };

export type OrderState =
  | { status: "pending"; createdAt: Date }
  | { status: "paid"; createdAt: Date; paidAt: Date; paymentId: string }
  | { status: "cancelled"; createdAt: Date; reason: string };

export function describe(order: OrderState): string {
  switch (order.status) {
    case "pending":
      return "awaiting payment";
    case "paid":
      return `paid via ${order.paymentId}`;
    case "cancelled":
      return `cancelled: ${order.reason}`;
    default: {
      const exhaustive: never = order;
      return exhaustive;
    }
  }
}

export function parseUserId(value: unknown): UserId {
  if (typeof value !== "string" || value.length === 0 || value.length > 64) {
    throw new Error("invalid user id");
  }
  return value as UserId;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function parseUser(value: unknown): { id: UserId; email: string } {
  if (!isRecord(value)) throw new Error("user must be an object");
  const id = parseUserId(value.id);
  const email = value.email;
  if (typeof email !== "string" || !email.includes("@")) throw new Error("invalid email");
  return { id, email };
}
```

### 3. Treat every external value as `unknown`

`fetch().json()` returns `any`; `JSON.parse` returns `any`; env vars are `string | undefined`. Casting them to interfaces is a lie the compiler believes.

```ts
// BAD: the compiler now trusts data the server never validated
const user = (await res.json()) as User;

// GOOD: validate and narrow at the boundary
const raw: unknown = await res.json();
const user = parseUser(raw); // throws or returns a typed value
```

Use a schema library (zod, valibot, arktype) for anything non-trivial; hand-written guards are fine for small shapes. The rule: **types end at the process boundary**.

### 4. Distinguish compile-time from runtime

| Guarantee | Compile time | Runtime |
| --- | --- | --- |
| Property shape | yes | only with validation |
| Enum membership | yes | only with validation |
| Non-null | yes (with strict) | no - JSON can contain null |
| Array element types | yes | no |
| Class instance | yes | yes (but structured-cloned data is not an instance) |

Never rely on `interface` for data you did not create.

### 5. Async correctness

- Mark `async` intentionally; never leave a promise unhandled (`@typescript-eslint/no-floating-promises`).
- `Promise.all` fails fast and leaves others running; `allSettled` for independent work where partial success is fine.
- Propagate `AbortSignal` for cancellation and timeouts.
- Avoid `forEach` with async callbacks (it does not await); use `for...of` or `Promise.all(items.map(...))`.
- Catch `unknown`, narrow with `instanceof Error`, keep `cause`.

### 6. Generics and advanced types with restraint

- Generic when the relationship between input and output types matters (`function first<T>(xs: T[]): T | undefined`), not to look clever.
- Prefer constraints over `any`.
- Conditional/mapped/template-literal types belong in libraries with type tests; they are a maintenance burden in app code.
- Export narrow, intentional types; `ReturnType`/`Parameters` for derivations.

### 7. Module and package hygiene

- ESM with explicit file extensions where required by the runtime; `verbatimModuleSyntax`.
- Package `exports` map, not deep imports into internals.
- Avoid barrel files that create cycles and defeat tree-shaking; import from the defining module.
- Enforce boundaries with lint rules (`no-restricted-imports`, dependency-cruiser).

### 8. Tests and type tests

- Runtime tests (vitest/jest) for behaviour, including invalid input.
- Type tests (`expectTypeOf`, `tsd`, or `// @ts-expect-error` with a reason) for library APIs.
- Test the parser with hostile input: null, arrays, extra fields, huge strings.
- Coverage is a diagnostic; test critical branches and error paths.

### 9. Toolchain gates

```bash
tsc --noEmit
eslint .            # typescript-eslint, no-floating-promises, no-explicit-any (reviewed)
prettier/biome --check .
vitest run
npm audit --omit=dev
```

## Decision Guide

| Question | Rule |
| --- | --- |
| `interface` or `type`? | `type` for unions and tuples; `interface` for extensible object contracts. Be consistent. |
| `any`? | Only at a boundary you are immediately narrowing, with a comment. Prefer `unknown`. |
| Type assertion? | Only after a runtime check or for a documented invariant; never for external data. |
| Enum? | Prefer `as const` object unions (erasable, tree-shakable). |
| Zod/valibot? | External data with non-trivial shape; hand guards for tiny shapes. |
| `useEffect` data fetch? | Prefer a data library; if not, abort + handle races. |
| `!` non-null? | Replace with a check or a better type. |
| `@ts-ignore`? | Never; `@ts-expect-error` with a reason if truly needed. |

## Verification

- `tsc --noEmit` clean with strict flags.
- Lint clean, including async rules.
- No `any` or unchecked assertions at boundaries (grep/review).
- Invalid external input rejected by tests.
- Exhaustive switches compile-error when a variant is added (test by adding one).
- Promise rejections handled (tests).
- Bundle does not contain secrets (scan).

## Common Mistakes

- `strict: false` or `skipLibCheck`-only safety.
- `as User` on `fetch`/`JSON.parse`.
- `any` spreading through inference.
- Non-null assertion `!` instead of handling `undefined`.
- `useEffect` fetching without abort (race: older response overwrites newer).
- `forEach(async ...)`.
- Over-engineered conditional types in app code.
- Enum runtime pitfalls.
- Barrel files and circular imports.
- `@ts-ignore` as a fix.
- Ignoring `noUncheckedIndexedAccess` (`arr[i]` may be undefined).
- Types duplicated from the backend and drifting.

## Security Considerations

- TypeScript types are erased: validate untrusted input at runtime (prototype pollution: reject `__proto__`/`constructor` keys when merging, use `Object.create(null)` or schema parsers).
- Never `eval` or `new Function` with input; avoid `innerHTML` with untrusted data (XSS) - use text content or sanitize.
- Frontend bundles are public: no secrets, no private API keys, no internal endpoints (`NEXT_PUBLIC_*` is public).
- Dependencies run code at install time: review and lock them; audit in CI.
- `catch (e)` is `unknown` - do not assume it is an Error with a safe message.
- Logging: redact tokens/PII; do not log full request bodies.
- SSR: server-only modules can leak into client bundles - check the build output.

## Deliverables

- Strict `tsconfig` and lint config in CI.
- Domain types (unions, brands, readonly) with exhaustiveness.
- Runtime validation at every external boundary.
- Async code with no floating promises and abort support.
- Tests: behaviour + invalid input + type tests for libraries.
- Documented public API types.

## Completion Criteria

- [ ] `tsc --noEmit` strict passes in CI.
- [ ] External data validated, not asserted.
- [ ] Domain state modelled as discriminated unions.
- [ ] Exhaustive switches enforced.
- [ ] No floating promises; cancellation supported.
- [ ] Lint and format gates enforced.
- [ ] Tests cover behaviour and hostile input.
- [ ] No secrets in the bundle; dependencies audited.
