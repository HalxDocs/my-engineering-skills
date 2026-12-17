---
name: rust-engineering
description: Write idiomatic Rust - ownership and borrowing, enums for state, typed errors, async without blocking, unsafe policy, clippy, and auditing.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: rust
    version: 0.1.0
    maturity: reviewed
    language: rust
    tags: [rust, ownership, lifetimes, error-handling, async, tokio, traits, unsafe, cargo]
    last_reviewed: "2026-12-17"
    references:
      - https://doc.rust-lang.org/book/
      - https://doc.rust-lang.org/nomicon/
      - https://rust-lang.github.io/api-guidelines/
---

# Rust Engineering

## Mission and Scope

Write Rust that is safe, idiomatic, and maintainable: model with enums and newtypes, let ownership guide design instead of fighting the borrow checker, use typed errors, keep async runtimes unblocked, treat `unsafe` as a reviewed exception, and gate quality with cargo tooling.

Examples here are illustrative snippets - this repository's validation has no Rust toolchain, so they are not compiled. Always verify with `cargo test` in your environment.

## When to Use

Use when:

- Writing or reviewing Rust (services, CLIs, libraries, systems code).
- Choosing between `Option`, `Result`, enums, traits, and generics.
- Debugging borrow-checker, lifetime, or `Send` errors.
- Setting up a Cargo workspace, lint, or audit policy.

When not to use:

- You need concurrency theory (`go-concurrency` concepts transfer; the mechanisms differ).
- The question is about a non-Rust stack.

## Required Inputs

- Rust version/edition (2021/2024) and toolchain (`rust-toolchain.toml`).
- Runtime: tokio/async-std/sync threads.
- Crate type (binary, library, WASM).
- MSRV if publishing.
- Platform targets.

## Workflow

### 1. Project setup

```bash
cargo new --bin service
cargo add tokio --features rt-multi-thread,macros,net,time
cargo fmt
cargo clippy --all-targets --all-features -- -D warnings
cargo test
cargo audit        # if cargo-audit installed
cargo deny check   # licenses, advisories, bans
```

Workspace layout for multi-crate repos:

```text
Cargo.toml          # [workspace] members
crates/
├── domain/         # pure types, no I/O
├── storage/        # DB adapters
└── api/            # binary, wiring
```

Pin `rust-version` (MSRV) in `Cargo.toml`, commit `Cargo.lock` for binaries, and use `--locked` in CI.

### 2. Model with the type system

```rust
pub struct UserId(u64);           // newtype: no mixing ids

pub enum OrderState {            // invalid states unrepresentable
    Pending,
    Paid { payment_id: String },
    Cancelled { reason: String },
}

pub fn describe(state: &OrderState) -> String {
    match state {
        OrderState::Pending => "awaiting payment".into(),
        OrderState::Paid { payment_id } => format!("paid via {payment_id}"),
        OrderState::Cancelled { reason } => format!("cancelled: {reason}"),
    }
}
```

Use enums instead of stringly-typed state and booleans; `Option<T>` for absence, `Result<T, E>` for failure; derive `Debug`, `Clone`, `PartialEq` deliberately.

### 3. Ownership: design, don't fight

- Take `&T` when reading, `&mut T` when mutating, `T` when consuming.
- `Clone` is a code smell only when it hides a design problem - sometimes it is the right call for small values. Justify it in review.
- Prefer borrowing in APIs (`fn parse(input: &str) -> Result<Ast, ParseError>`).
- Split structs so borrows do not overlap (`let (reader, writer) = state.split();`).
- Use `Cow<'_, str>` when sometimes owned; `Arc<T>` for shared immutable data.
- Avoid `Arc<Mutex<Everything>>` - it is shared mutable global state with extra steps.

Common errors and the real fixes:

| Error | Usual fix |
| --- | --- |
| borrow of moved value | Reorder, borrow instead of move, or restructure ownership |
| cannot borrow as mutable because also borrowed as immutable | Shrink the borrow scope; split fields |
| lifetime may not live long enough | Return owned data, take ownership, or restructure the design |
| future is not `Send` | Don't hold a non-Send guard across `.await` (e.g. `MutexGuard`) |

### 4. Errors

```rust
#[derive(Debug, thiserror::Error)]
pub enum StoreError {
    #[error("order {0} not found")]
    NotFound(u64),
    #[error("database unavailable")]
    Unavailable(#[source] sqlx::Error),
}

// boundaries: add context
let row = sqlx::query_as(...).fetch_one(&pool).await
    .map_err(StoreError::Unavailable)?;
```

Rules: library errors are typed enums (`thiserror`); applications may use `anyhow` at the top with context (`anyhow::Context`), but business logic keeps typed errors; never `unwrap()`/`expect()` outside tests, `main` setup, or proven invariants (with a comment); preserve sources; don't panic for recoverable conditions.

### 5. Async

- Use one runtime (tokio for services); `#[tokio::main]` only in binaries.
- Never block the runtime: use `tokio::task::spawn_blocking` for sync I/O/CPU, or a separate thread pool.
- Hold no lock across `.await` (esp. `std::sync::MutexGuard`) - use `tokio::sync::Mutex` only when you must await while holding it.
- Bound concurrency: `futures::stream::iter(...).buffer_unordered(16)` or a semaphore. Unbounded `join_all` over 10k URLs is an outage.
- Cancellation: `tokio::time::timeout`, `select!` (beware cancellation safety of branches), `CancellationToken`.
- Channels: `tokio::sync::mpsc` with capacity for backpressure; `oneshot` for request/response; `broadcast` for fan-out.
- Spawned tasks need a lifetime story: keep `JoinHandle`s, propagate errors, and cancel on shutdown.

### 6. Traits and generics

```rust
pub trait Clock: Send + Sync {
    fn now(&self) -> chrono::DateTime<chrono::Utc>;
}

pub fn retry<F, T, E>(mut op: F, attempts: usize) -> Result<T, E>
where
    F: FnMut() -> Result<T, E>,
{
    let mut last = None;
    for _ in 0..attempts {
        match op() {
            Ok(value) => return Ok(value),
            Err(err) => last = Some(err),
        }
    }
    Err(last.expect("attempts > 0"))
}
```

Prefer generics for zero-cost abstraction and `dyn Trait` for runtime flexibility/object safety; define traits where they are used (like Go interfaces); avoid over-generalizing.

### 7. Concurrency and shared state

- Threads for CPU-bound (`rayon` for data parallelism), tasks for I/O.
- Atomics for counters/flags; `Mutex`/`RwLock` for invariants; channels for ownership transfer.
- `Send` = transferable across threads; `Sync` = shareable by reference. The compiler enforces it - understand the error instead of reaching for `unsafe impl`.
- Deadlocks happen in Rust too (lock ordering, holding across await).

### 8. Testing

```rust
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_empty_id() {
        assert!(UserId::parse("").is_err());
    }
}
```

Unit tests in-module, integration tests in `tests/`, doc tests in comments (`///`), property tests with `proptest`, snapshot tests with `insta`. `cargo test --all-features` in CI; `cargo llvm-cov` for coverage if desired.

### 9. `unsafe` policy

- Forbidden unless justified; every `unsafe` block has a `// SAFETY:` comment explaining the invariants.
- Minimize the block; encapsulate behind a safe API with tests (including Miri: `cargo +nightly miri test`).
- Prefer safe abstractions and well-audited crates over hand-rolled `unsafe`.

### 10. Security

- Minimize dependencies; audit (`cargo audit`), check licenses (`cargo deny`), and review new crates.
- Integer overflow: debug builds panic, release wraps - use `checked_*`/`saturating_*` for inputs.
- Untrusted input: bounds, size limits, no `from_utf8_unchecked` on untrusted data.
- Command execution: `std::process::Command` with args, never a shell with input.
- Path traversal: canonicalize and verify containment.
- Secrets: `zeroize`/`secrecy`, never in `Debug` output or logs.
- TLS: `rustls` with verified certificates; never disable verification.
- Deserialization (serde) of untrusted input: bound sizes and validate.

## Decision Guide

| Question | Rule |
| --- | --- |
| `String` or `&str`? | `&str` in inputs, `String` when you own/build it. |
| `Box<dyn Error>` or typed enum? | Typed in libraries and domain; `Box<dyn Error>`/`anyhow` at the app edge. |
| `Mutex` or channel? | Channel to transfer ownership/sequence work; Mutex for shared invariants. |
| `async` or threads? | Async for I/O-heavy services; threads/rayon for CPU-bound. |
| Clone? | Small immutable values: fine. Large graphs: use `Arc`. |
| `unwrap`? | Tests/setup only; otherwise `?` or an explicit error. |

## Verification

- `cargo fmt --check`, `cargo clippy -- -D warnings`, `cargo test --all-features` pass.
- No `unwrap`/`expect`/`panic!` in library paths (grep).
- Every `unsafe` block has a safety comment and tests.
- `cargo audit`/`cargo deny` clean or triaged.
- Async code has no blocking calls (clippy catches some).
- Bounded concurrency in fan-out paths.
- No secrets in logs/Debug.
- MSRV builds.

## Common Mistakes

- Cloning to silence the borrow checker.
- `Arc<Mutex<T>>` as a default architecture.
- Holding a `std::sync::MutexGuard` across `.await`.
- Blocking calls inside async (file I/O with `std::fs`, `reqwest` blocking, heavy CPU).
- Unbounded `join_all`/spawn loops.
- `unwrap()` in production paths.
- Stringly-typed state and errors.
- `unsafe` without invariants or tests.
- Fighting lifetimes instead of restructuring (returning owned data often solves it).
- Ignoring `#[must_use]` results.
- Panicking in a library.
- Not pinning toolchain/MSRV in CI.

## Security Considerations

Memory safety is Rust's strength, but logic bugs remain: use input bounds, checked arithmetic, safe paths, verified TLS, least-privilege processing, and audited dependencies. Supply chain matters (`cargo audit`, lockfile review, registry pinning). Unsafe code and FFI are the security-critical exceptions - review and test them hardest. Do not log secrets; derive `Debug` carefully for types containing them.

## Deliverables

- Cargo workspace with pinned toolchain/MSRV and committed lockfile for binaries.
- Domain types with enums/newtypes and typed errors.
- Async code with bounded concurrency, timeouts, cancellation.
- Tests: unit, integration, property where useful.
- Lint/audit/deny gates in CI.
- Unsafe policy documented.

## Completion Criteria

- [ ] `cargo fmt`, clippy (deny warnings), tests pass.
- [ ] No `unwrap`/panic in library code.
- [ ] Errors typed and sourced; context at boundaries.
- [ ] No blocking in async; concurrency bounded.
- [ ] Locks not held across await.
- [ ] `unsafe` justified and tested.
- [ ] Dependencies audited and licensed.
- [ ] Secrets not logged.
- [ ] MSRV and toolchain pinned.
