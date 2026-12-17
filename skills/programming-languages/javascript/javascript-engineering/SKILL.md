---
name: javascript-engineering
description: Write modern JavaScript correctly - ESM, async and the event loop, equality and coercion traps, errors, immutability, and security.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: javascript
    version: 0.1.0
    maturity: reviewed
    language: javascript
    tags: [javascript, node, esm, async, promises, event-loop, closures, security]
    last_reviewed: "2026-12-16"
    references:
      - https://developer.mozilla.org/en-US/docs/Web/JavaScript
      - https://nodejs.org/docs/latest/api/
      - https://github.com/goldbergyoni/nodebestpractices
---

# JavaScript Engineering

## Mission and Scope

Write JavaScript that behaves predictably: explicit modules, correct async and event-loop reasoning, strict equality, immutable data, real error handling, and boundary validation. TypeScript is covered separately; this skill is the runtime language and Node/browser behaviour.

## When to Use

Use when:

- Writing or reviewing JavaScript (Node, browser, tooling, scripts).
- Debugging async ordering, `this`, coercion, or memory/event-loop issues.
- A project is plain JS and adding types is not an option (use JSDoc + `checkJs`).
- Choosing between ESM and CommonJS.

When not to use:

- A TypeScript codebase - use `typescript-engineering` first.
- Framework-specific architecture (React: `react-frontend-architecture`).

## Required Inputs

- Runtime and version (Node LTS, browser targets, Bun/Deno).
- Module system (ESM preferred; CJS interop constraints).
- Environment: server, browser, edge, CLI.
- Tooling (lint/format/test).
- Whether types via JSDoc are acceptable.

## Workflow

### 1. Start with modern, strict foundations

- ESM (`import`/`export`); set `"type": "module"` in `package.json`.
- `const` by default, `let` only when reassignment is real, never `var`.
- Optional chaining (`?.`) and nullish coalescing (`??`) instead of defensive `&&` chains.
- `node:` prefixes for built-ins (`node:fs/promises`).
- Modules are strict mode automatically; scripts are not - prefer modules.

### 2. Treat data across boundaries as unknown

```js
export function parseOrder(value) {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new TypeError("order must be an object");
  }
  const { id, totalCents } = value;
  if (typeof id !== "string" || id.length === 0) {
    throw new TypeError("id must be a non-empty string");
  }
  if (!Number.isSafeInteger(totalCents) || totalCents < 0) {
    throw new TypeError("totalCents must be a non-negative integer");
  }
  return Object.freeze({ id, totalCents });
}
```

Verified with `node --test` in the repository's validation. JSON, `fetch` responses, env vars, and message payloads are all untrusted; validate once at the boundary and pass typed (JSDoc) values inward.

### 3. Async and the event loop

```text
macrotask queue: timers, I/O callbacks
microtask queue: promise callbacks, queueMicrotask - drained before the next macrotask
```

Rules:

- `async` functions return promises; an unhandled rejection can crash Node (or vanish in browsers) - always handle, and set `process.on("unhandledRejection")` for last-resort logging.
- `Promise.all` rejects fast but does not cancel siblings; `Promise.allSettled` for partial results; `for await` for streams.
- Never `await` inside `Array.forEach` (the callback is not awaited) - use `for...of` or `Promise.all(items.map(...))`.
- Use `AbortController` for cancellation and timeouts (`AbortSignal.timeout(5000)`).
- Do not block the event loop with CPU-heavy work: move it to `worker_threads` or a child process.
- Sequential only when there is a real dependency; otherwise parallelize.

### 4. Equality, truthiness, coercion

```js
0 == "0"        // true  - never use ==
0 === "0"       // false
NaN === NaN     // false - use Number.isNaN(x)
Object.is(x, NaN) // true
[] == false     // true - the coercion swamp
if ("0") {}     // truthy! non-empty strings are truthy
```

Rules: `===` always (except `== null` as a deliberate "null or undefined" check, if the codebase allows it), `Number.isNaN`, `Number.isFinite`, explicit `Number(...)` conversions. Beware falsy values: `0`, `""`, `NaN`, `null`, `undefined`, `false` - use `??` for defaults, not `||`, when `0`/`""` are valid.

### 5. `this`, closures, prototypes

- Arrow functions capture `this` lexically; regular functions get it from the call site - choose deliberately.
- Closures capture variables, not values: `var` in loops gave the classic bug; `let`/`const` are per-iteration.
- `class` is prototype-based sugar; private fields (`#x`) are actually private.
- Avoid monkey-patching built-ins.

### 6. Immutability and copies

```js
const copy = { ...obj };            // shallow
const list = [...arr];              // shallow
const deep = structuredClone(obj);  // deep (Node 17+, modern browsers)
Object.freeze(obj);                // shallow only!
```

Prefer immutable updates (`{ ...state, x: 1 }`) in shared state; know that spread and freeze are shallow.

### 7. Errors

```js
class NotFoundError extends Error {
  constructor(id) {
    super(`resource ${id} not found`, { cause: undefined });
    this.name = "NotFoundError";
    this.id = id;
  }
}

try {
  await load();
} catch (err) {
  if (err instanceof NotFoundError) return fallback();
  throw err; // never swallow unknown errors
}
```

Rules: throw `Error` instances, never strings; add `cause` when rethrowing (`throw new Error("load failed", { cause: err })`); catch only what you handle; distinguish expected (validation) from unexpected (bug); don't use exceptions for normal control flow in hot paths.

### 8. Modules and packages

- `package.json` with `"exports"`, `"engines"`, exact-ish ranges and a lockfile committed.
- ESM/CJS interop: default imports from CJS, `createRequire` for legacy.
- Avoid deep imports into another package's internals.
- Pin and audit dependencies (see `supply-chain-security`).

### 9. Testing and tooling

```bash
node --test                 # built-in runner for simple cases
npx vitest run              # or jest
npx eslint .
npx prettier --check .
node --check file.mjs
npm audit --omit=dev
```

Test behaviour, table-driven edge cases, and hostile inputs. DOM tests via jsdom/happy-dom.

## Decision Guide

| Question | Rule |
| --- | --- |
| ESM or CJS? | ESM for new code; CJS only for compatibility. |
| `??` or `||`? | `??` when `0`/`""` are valid; `||` for genuine falsy fallback. |
| `for...of` or `.map`? | `.map` for transforming to a value; `for...of` for async/sequential/side effects. |
| Clone or mutate? | Clone for shared state; mutate local, unshared structures for performance if measured. |
| JSDoc or TS? | TS for new projects; JSDoc + `checkJs` for existing JS. |
| Worker thread? | For CPU-heavy or blocking work. |
| `null` or `undefined`? | Pick a convention and document it; don't mix. |

## Verification

- `node --check` / lint / tests pass.
- Boundary parsers reject hostile shapes (test null, arrays, strings, negative, NaN, Infinity, huge values).
- No `==` (except deliberate), no unhandled promises (lint rule `no-floating-promises` if eslint configured).
- Event loop not blocked under load (measured latency).
- No `innerHTML` with untrusted data.
- Dependencies locked and audited.

## Common Mistakes

- `==` and truthiness traps.
- `await` in `forEach`.
- Unhandled promise rejections.
- Mutating shared objects (spread is shallow).
- `var` and closure capture bugs.
- `this` lost when passing a method as a callback.
- Blocking the event loop.
- Catching and swallowing errors.
- `JSON.parse` on untrusted input without validation.
- Prototype pollution via `Object.assign({}, userInput)` or recursive merge.
- `parseInt` without a radix; `Number("12px")` -> NaN surprise.
- Implicit global variables.
- Comparing dates by object identity.
- Using `new Date("2026-12-16")` across time zones without care.

## Security Considerations

- XSS: never assign untrusted strings to `innerHTML`; use `textContent` or a maintained sanitizer; add CSP.
- Prototype pollution: reject `__proto__`, `constructor`, `prototype` keys when merging; use null-prototype objects or schema validation.
- Avoid `eval`, `new Function`, and `setTimeout("string")`.
- ReDoS: beware catastrophic regex with user input; bound input length or use a safe library.
- In Node: never pass user input to `child_process` with `shell: true`; validate paths against a base directory; restrict SSRF for user-supplied URLs; set timeouts on outbound requests.
- Secrets never in client bundles; env vars in server code only.
- Supply chain: lockfile, audit, review install scripts.
- Treat `catch (err)` as unknown - it may be anything thrown.

## Deliverables

- ESM modules with boundary validation and JSDoc types.
- Async code with handled promises and cancellation.
- Tests covering hostile input and async ordering.
- Lint/format/test scripts in CI.
- Dependency lockfile.

## Completion Criteria

- [ ] ESM, no `var`, strict equality.
- [ ] Boundary data validated.
- [ ] Promises handled; no await-in-forEach; cancellation supported.
- [ ] Event loop not blocked.
- [ ] Errors are `Error` instances and propagate.
- [ ] Shallow/deep copy semantics understood.
- [ ] Tests pass and cover edge cases.
- [ ] Lint and dependencies audited.
- [ ] Security checklist reviewed.
