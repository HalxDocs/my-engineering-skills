---
name: java-engineering
description: Write modern Java - records, sealed types, pattern matching, exception discipline, virtual threads, JVM tuning basics, and dependency security.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: java
    version: 0.1.0
    maturity: reviewed
    language: java
    tags: [java, jvm, records, sealed-interfaces, virtual-threads, concurrency, spring, security]
    last_reviewed: "2026-12-17"
    references:
      - https://dev.java/
      - https://openjdk.org/jeps/444
      - https://docs.oracle.com/en/java/javase/21/
---

# Java Engineering

## Mission and Scope

Write Java that a modern Java engineer would recognize: records and sealed types for data, exhaustive pattern matching, disciplined exceptions and nullability, correct concurrency (virtual threads for blocking I/O), measured JVM settings, and dependency hygiene.

Examples are careful snippets; no Java toolchain is available in this repository's validation, so they are not compiled here. Verify with your build (`./mvnw verify` or `./gradlew test`).

## When to Use

Use when:

- Writing or reviewing Java services, libraries, or CLIs.
- Choosing Java language features (records, sealed interfaces, switch patterns).
- Debugging concurrency, memory, GC, or thread-pool issues.
- Reviewing Spring/Jakarta code where the framework hides transaction and proxy behaviour.
- Setting up Maven/Gradle builds and dependency scanning.

When not to use:

- Kotlin/Scala-specific questions.
- Pure JVM tuning at the OS level (still relevant, but pair with the ops skills).

## Required Inputs

- Java version (LTS: 17, 21, 25) and whether preview features are allowed.
- Build tool (Maven/Gradle) and wrapper presence.
- Framework (Spring Boot, Quarkus, Micronaut, plain).
- Deployment (container, heap limits, CPU).
- Concurrency profile (blocking I/O vs CPU).

## Workflow

### 1. Toolchain and build

- Use a current LTS (21+ where possible; virtual threads are final in 21).
- Commit the build wrapper (`mvnw`, `gradlew`) and pin plugin/dependency versions (BOMs).
- Enable compiler warnings (`-Xlint:all`) and fail on them where practical.
- Use `-parameters` for Spring/reflection-based frameworks.
- Dependency scanning (OWASP dependency-check, Snyk, Gradle dependency verification), lock/verify checksums for reproducibility.
- `jlink`/`jpackage` or a layered container image for runtime.

### 2. Model with modern types

```java
public record OrderId(long value) {
    public OrderId {
        if (value <= 0) throw new IllegalArgumentException("order id must be positive");
    }
}

public sealed interface OrderState
        permits Pending, Paid, Cancelled {
    record Pending(Instant createdAt) implements OrderState {}
    record Paid(Instant createdAt, String paymentId) implements OrderState {}
    record Cancelled(Instant createdAt, String reason) implements OrderState {}
}

public static String describe(OrderState state) {
    return switch (state) {
        case Pending p -> "awaiting payment since " + p.createdAt();
        case Paid p -> "paid via " + p.paymentId();
        case Cancelled c -> "cancelled: " + c.reason();
    }; // exhaustive: no default needed with sealed types
}
```

Records for immutable data carriers, sealed interfaces for closed hierarchies, pattern matching for exhaustive switches. Validate invariants in compact constructors.

### 3. Nullability and Optional

- `Optional<T>` as a return type only - not fields, parameters, or collections.
- Never return `null` for collections/maps - return empty.
- Annotate (`@Nullable`/`@NonNull`, JSpecify) and enforce with tooling where available.
- `Objects.requireNonNull(arg, "arg")` at public boundaries.
- `orElseThrow` for required values; `map`/`flatMap` for chains - don't call `get()` casually.

### 4. Exceptions

- Unchecked exceptions for programming errors (`IllegalArgumentException`, `IllegalStateException`).
- A domain exception hierarchy for expected business failures, mapped at the boundary (HTTP status, gRPC code).
- Checked exceptions only where the API contract requires recovery and the team agrees.
- try-with-resources for everything `AutoCloseable`.
- Never `catch (Exception e) {}`; log once at the boundary and preserve the cause (`new ServiceException("...", e)`).
- Do not use exceptions for normal control flow.

### 5. Streams and collections

- Streams for transformations, not for loops with side effects.
- `collect(Collectors.toUnmodifiableList())` or `toList()` for results.
- Do not modify a collection while streaming it.
- Parallel streams only with a measured CPU-bound workload and no shared mutable state.
- Close streams backed by resources.
- Choose collections deliberately (`ArrayList` vs `LinkedList` - the latter is almost never what you want; `HashMap` vs `TreeMap`; concurrent collections).

### 6. Concurrency

- Blocking I/O at scale: virtual threads (Java 21+) with an executor per task, or `Executors.newVirtualThreadPerTaskExecutor()`. Do not pool virtual threads.
- CPU-bound: fixed platform thread pool sized to cores (or parallel streams/fork-join with measurement).
- Avoid shared mutable state; prefer immutability and message passing.
- `CompletableFuture` for composition, with explicit exception handling (`handle`, `exceptionally`, `whenComplete`).
- Use `java.util.concurrent` primitives, not `synchronized` monsters; `ReentrantLock.tryLock(timeout)` to avoid deadlocks.
- Beware pinning virtual threads on `synchronized` blocks and JNI (fixed in later JDKs; know your version).
- Structured concurrency (preview in 21+) when available.
- Always name threads, bound queues (`LinkedBlockingQueue` with capacity), reject policies, and shut down executors.

### 7. JVM behaviour

- Containers: `-XX:MaxRAMPercentage=75` instead of a hardcoded `-Xmx`.
- GC: G1 is the default; ZGC for very low pause requirements at large heaps; Shenandoah as an alternative. Measure with GC logs (`-Xlog:gc*`).
- Heap dumps on OOM (`-XX:+HeapDumpOnOutOfMemoryError`), thread dumps (`jcmd <pid> Thread.print`), JFR for profiles (`-XX:StartFlightRecording`).
- Do not cargo-cult flags; measure before and after.
- Metaspace, direct buffers, and thread stacks are outside the heap - account for them.

### 8. Persistence and Spring specifics

- Connection pool (HikariCP) sized to the DB, timeouts set.
- `@Transactional` is proxy-based: self-invocation bypasses it; put it at the service boundary; know propagation and rollback rules (`RuntimeException` rolls back, checked does not by default).
- JPA: fetch joins or entity graphs to avoid N+1; don't let lazy loading escape the transaction; DTO projections for reads.
- Migration tool (Flyway/Liquibase) versioned and reviewed.

### 9. Testing

- JUnit 5 + AssertJ, parameterized tests, fixtures via `@TempDir`.
- Testcontainers for databases/brokers - the real engine, not H2.
- Mockito for boundaries only, not for the class under test.
- Integration tests against the real HTTP stack (`@SpringBootTest(webEnvironment = RANDOM_PORT)` or `MockMvc`).
- `@Timeout` to prevent hangs; avoid `Thread.sleep`.

### 10. Security

- Never Java-deserialize untrusted data (`ObjectInputStream` is inherently dangerous - use JSON with a schema).
- XML parsers: disable external entities (XXE).
- SQL: `PreparedStatement`/JPA parameters, never string concatenation.
- Log4Shell lesson: never log attacker-controlled strings that get looked up; keep logging libraries current and disable JNDI lookups where possible.
- Path traversal: normalize and verify containment.
- Secrets: env/secret manager, never in `application.properties` committed to git.
- Spring Security at the edge: authentication + authorization per endpoint/object; CSRF for cookie sessions; CORS explicit.
- Keep dependencies patched; scan in CI; SBOM where required.

## Decision Guide

| Question | Rule |
| --- | --- |
| Record or class? | Record for immutable data; class when identity/mutability/lifecycle is needed. |
| Sealed or open interface? | Sealed for closed state machines/exhaustive switches; open for extension points. |
| Checked or unchecked? | Unchecked by default in modern code; checked only with an agreed recovery contract. |
| Optional? | Return types only. |
| Virtual or platform threads? | Virtual for blocking I/O; platform pool for CPU-bound. |
| Stream or loop? | Stream for pure transformations; loop when side effects or complex control flow. |
| `synchronized` or `j.u.c`? | `j.u.c` with timeouts for anything non-trivial. |
| H2 or Testcontainers? | The real engine. |

## Verification

- Build and tests pass (`./mvnw verify`, `./gradlew check`).
- Compiler warnings addressed; lint/spotbugs/error-prone configured.
- No `catch (Exception)` swallowing or `printStackTrace` in production paths.
- Thread pools bounded, named, and shut down; no leaked executors.
- Heap within container limits (load test).
- N+1 queries checked with logs/metrics.
- Dependency scan clean or triaged.
- Deserialization/XXE/SQL injection checklist reviewed.

## Common Mistakes

- `Optional` fields/parameters.
- Returning `null` collections.
- Swallowing exceptions or logging and rethrowing.
- Unbounded thread pools/queues.
- Pooling virtual threads.
- `@Transactional` self-invocation not applying.
- Lazy-loading outside the transaction.
- Mutable `static` state and singletons holding request data.
- `==` for string comparison.
- Float for money (use `BigDecimal`).
- Mutable default field sharing.
- Ignoring `equals`/`hashCode` contracts.
- Unmeasured GC flags.
- H2 for tests.

## Security Considerations

The JVM is memory-safe, but deserialization, JNDI/logging, XXE, SQL injection, and dependency vulnerabilities are classic Java failure modes. Enforce parameterized queries, safe parsers, patched dependencies, least-privilege DB users, TLS, and per-object authorization. Java serialization of untrusted data is a remote code execution risk - reject it in review. Containers should be non-root, read-only where possible, with a security manager not relied upon (deprecated).

## Deliverables

- Build wrapper with pinned dependencies and scanning.
- Domain model with records/sealed types and validated invariants.
- Exception hierarchy and boundary mapping.
- Concurrency design with bounded executors.
- JVM flags justified and measured.
- Tests: unit, integration with Testcontainers.
- Security review checklist.

## Completion Criteria

- [ ] LTS toolchain pinned; build reproducible.
- [ ] Records/sealed types used where they fit.
- [ ] Nullability discipline; no null collections.
- [ ] Exceptions meaningful, no swallowing.
- [ ] Executors bounded/named/shutdown; virtual threads used correctly.
- [ ] Heap/GC sensible for the container and measured.
- [ ] Transactions at the service boundary, verified.
- [ ] N+1 avoided; queries indexed.
- [ ] Tests run against real dependencies.
- [ ] Dependencies scanned; deserialization/XXE/SQL review done.
