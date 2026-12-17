---
name: go-config-logging
description: Configure and observe Go services - typed config precedence, fail-fast validation, slog structure, redaction, and correlation.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, configuration, logging, slog, observability, twelve-factor, secrets]
    last_reviewed: "2026-12-16"
    references:
      - https://12factor.net/config
      - https://pkg.go.dev/log/slog
      - https://go.dev/blog/slog
---

# Go Configuration and Logging

## Mission and Scope

Configure Go services predictably (explicit precedence, typed values, fail-fast validation, redacted secrets) and log them usefully (structured fields, stable keys, levels with meaning, request correlation, no sensitive data).

## When to Use

Use when:

- Bootstrapping a service, CLI, or worker.
- Debugging "works locally, wrong in staging" configuration issues.
- Designing log context for production observability.
- Reviewing code that reads env vars or logs request data.

When not to use:

- Metrics and tracing design - see observability skills.
- Secret management infrastructure - see security/cloud skills.

## Required Inputs

- Deployment environments and how config is supplied (env, file, flags, secret manager).
- Required vs. optional settings and their defaults.
- Log destination (stdout for containers), retention, and access policy.
- Data classification for anything that could be logged.

## Workflow

### 1. Define precedence explicitly

Standard order: **flags > environment > config file > defaults**. Document it in `--help` and the README. Never let two sources silently disagree - print the effective config (redacted) at startup at debug/info level.

### 2. Define a typed config struct

```go
type Config struct {
    Addr    string
    Timeout time.Duration
    APIKey  string
}
```

Rules:

- Parse once at startup into typed values; no `os.Getenv` scattered through business logic.
- Validate everything (required, ranges, URLs, durations) and return all errors together, not one at a time.
- Fail fast: a misconfigured service should refuse to start, not run half-configured.
- Provide defaults that are safe (loopback, short timeouts, features off).
- Never give secrets defaults.

### 3. Verified loader and logger

This package compiles with `go vet` in the repository's validation:

```go
package config

import (
	"fmt"
	"log/slog"
	"os"
	"strings"
	"time"
)

type Config struct {
	Addr    string
	Timeout time.Duration
	APIKey  string
}

// Load reads configuration from the environment, applying defaults and
// failing fast on invalid values.
func Load() (Config, error) {
	cfg := Config{Addr: ":8080", Timeout: 5 * time.Second}
	if v := os.Getenv("ADDR"); v != "" {
		cfg.Addr = v
	}
	if v := os.Getenv("TIMEOUT"); v != "" {
		d, err := time.ParseDuration(v)
		if err != nil {
			return Config{}, fmt.Errorf("TIMEOUT: %w", err)
		}
		cfg.Timeout = d
	}
	cfg.APIKey = os.Getenv("API_KEY")
	if cfg.APIKey == "" {
		return Config{}, fmt.Errorf("API_KEY is required")
	}
	return cfg, nil
}

// String redacts secrets so config dumps are safe to log.
func (c Config) String() string {
	return fmt.Sprintf("Config{Addr:%q Timeout:%s APIKey:[REDACTED]}", c.Addr, c.Timeout)
}

// NewLogger builds a structured logger; level is one of debug/info/warn/error.
func NewLogger(level string) (*slog.Logger, error) {
	level = strings.ToLower(strings.TrimSpace(level))
	if level == "" {
		level = "info"
	}
	var lvl slog.Level
	if err := lvl.UnmarshalText([]byte(level)); err != nil {
		return nil, fmt.Errorf("LOG_LEVEL: %w", err)
	}
	return slog.New(slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{Level: lvl})), nil
}
```

### 4. Log with structure and meaning

```go
logger.Info("server started", "addr", cfg.Addr, "timeout", cfg.Timeout)
logger.Error("charge failed", "order_id", id, "err", err, "attempt", n)
```

Rules:

- Key-value pairs with stable, snake_case keys; the message is a short constant-ish phrase.
- Log at boundaries where you have context; wrap errors in between (see `go-errors`).
- One log per outcome - no log-and-return duplication.
- Include correlation ids (`request_id`, `job_id`, `trace_id`) via `logger.With`.
- Levels: `Debug` for development detail, `Info` for lifecycle events, `Warn` for degraded but handled, `Error` for failed operations requiring attention.
- Never interpolate untrusted input into the message (log injection); pass it as a field.
- Use `slog.Group` for related fields; `LogAttrs` in hot paths.

### 5. Redact by construction

- Never log tokens, passwords, cookies, authorization headers, full request bodies, or PII.
- Wrap sensitive types so `%v` cannot leak them (see `Config.String` above).
- Sanitize errors before logging if they may embed request data.
- Audit logs are a separate, deliberately designed stream (who did what, retention, access controls) - not the application log.

### 6. Configure per environment

| Environment | Log format | Level | Config source |
| --- | --- | --- | --- |
| Local dev | Text (slog.TextHandler) | Debug | flags/file |
| CI | Text | Info | env |
| Staging/production | JSON | Info (Debug on demand) | env + secret manager |

JSON in containers for ingestion; text locally for humans. Do not change the log format at runtime based on a TTY in a service.

### 7. Validate at startup

```go
cfg, err := config.Load()
if err != nil {
    fmt.Fprintln(os.Stderr, "configuration error:", err)
    os.Exit(2)
}
logger, err := config.NewLogger(os.Getenv("LOG_LEVEL"))
if err != nil {
    fmt.Fprintln(os.Stderr, "logger error:", err)
    os.Exit(2)
}
logger.Info("starting", "config", cfg) // redacted String()
```

## Decision Guide

| Question | Rule |
| --- | --- |
| Env var vs. flag? | Flags for per-invocation choices (CLI); env for deployment config; file for complex static config. |
| Fail fast or degrade? | Fail on required/invalid config; degrade only for explicitly optional features, with a warning. |
| Log level in production? | Info by default, Debug toggled at runtime or per-request when safe. |
| Log the error or the context? | Both: operation context as fields, error as `err` (slog renders it). |
| Multiple errors from validation? | `errors.Join` and report all before exiting. |
| Config struct or global? | Pass a struct; no package-level globals for testability. |
| Reload at runtime? | Only if you support it properly (SIGHUP/file watch) with validation and rollback on invalid config; otherwise restart. |

## Verification

- Invalid/missing config produces a clear message and non-zero exit.
- Defaults applied and visible in the effective-config dump.
- Logs are valid JSON in production mode (`| jq .`).
- No secrets appear in logs (grep for test fixtures, review error paths).
- Correlation id present across a request/job lifecycle.
- Log volume measured (lines per request, per job) - no debug spam at Info.

## Common Mistakes

- **`os.Getenv` everywhere**, with inconsistent defaults and no validation.
- **Silent fallback** to a default when a required value is missing.
- **Logging config including secrets** (struct printed with `%+v`).
- **Dynamic log messages** that break aggregation (`"user " + id + " failed"` instead of a field).
- **Everything at Error level**, so real errors are invisible.
- **Logging and returning the same error** at every layer.
- **No request/job correlation id**.
- **JSON logs to a TTY / text logs to a log pipeline** mismatch.
- **Changing global logger state in tests** without restoring it.
- **Logging full request bodies** "for debugging" that ship to production.
- **Reading env inside library packages** instead of the composition root.

## Security Considerations

- Secrets come from a secret manager or environment, never from committed files; redact them in every representation.
- Treat log content as a data-retention decision: PII in logs must be minimized, protected, and expired per policy.
- Never log raw untrusted input as the format string (log injection) - fields only.
- Restrict log access; logs often contain more sensitive data than the database.
- Validation errors shown to users should not echo secrets.
- Config files that may contain secrets should be `0600` and gitignored.

## Deliverables

- Typed config with precedence, defaults, validation, and redacted dump.
- Structured logger setup per environment.
- Correlation-id strategy.
- Tests for config parsing and log redaction.
- Documentation of settings and precedence.

## Completion Criteria

- [ ] Precedence documented and implemented in one place.
- [ ] Typed config validated at startup; invalid config exits non-zero with a clear message.
- [ ] Secrets redacted everywhere, including error paths.
- [ ] Structured logs with stable keys and correlation ids.
- [ ] Levels used consistently; no debug spam at Info.
- [ ] Log format appropriate per environment.
- [ ] Tests cover config defaults, invalid values, and redaction.
- [ ] No `os.Getenv` outside the config package.
