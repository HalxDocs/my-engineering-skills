---
name: go-cli
description: Build Go command-line tools that compose - exit codes, streams, config precedence, signals, testable run(), and safe defaults.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, cli, command-line, flags, configuration, signals, goreleaser]
    last_reviewed: "2026-12-16"
    references:
      - https://pkg.go.dev/flag
      - https://clig.dev/
      - https://github.com/spf13/cobra
---

# Go CLI Engineering

## Mission and Scope

Build command-line tools that behave like good Unix citizens: composable streams, meaningful exit codes, non-interactive by default, explicit configuration precedence, context-aware cancellation, and a testable core that does not call `os.Exit` deep in the call stack.

Covers single-binary tools in Go. Shell scripting belongs elsewhere.

## When to Use

Use when:

- Creating a Go CLI (developer tool, operator utility, batch job).
- Refactoring a `main()` that is 800 lines of flags and logic.
- Making a tool CI-friendly and scriptable.
- Adding subcommands, config files, or safe destructive operations.

When not to use:

- A one-off script - a shell script may be the right tool.
- Long-running services (see `go-http-services`).

## Required Inputs

- Users and usage contexts (humans interactive, CI, other programs).
- Inputs: flags, args, env vars, config file, stdin.
- Side effects and their reversibility (files, network, database).
- Distribution targets (OS/arch, package managers, Homebrew, containers).
- Exit-code contract if other tools depend on it.

## Design Rules

1. **Streams**: results to stdout, diagnostics/errors to stderr. Never mix.
2. **Exit codes**: 0 success, 1 generic failure, 2 usage error, 126/127/130 conventional (not executable / not found / interrupted). Document any custom codes.
3. **Composability**: read stdin when piped, support `-` where a file is expected, avoid prompts when not a TTY.
4. **Configuration precedence**: flags > environment > config file > defaults. Document it in `--help`.
5. **Machine output**: `--json` (or `-o json`) alongside human output; stable schema; no color when not a TTY or `NO_COLOR` is set.
6. **Safety**: destructive actions require explicit confirmation or `--yes`, and offer `--dry-run`.
7. **Idempotency**: re-running should be safe where possible.
8. **Help**: `-h/--help` works for every command; examples included.
9. **Cancellation**: `signal.NotifyContext` for SIGINT/SIGTERM; pass `ctx` down.
10. **Version**: `--version` printed from build-time ldflags.

## Workflow

### 1. Structure for testability

```text
cmd/<tool>/main.go     # 10-20 lines: context, run(), os.Exit
internal/cli/          # run(ctx, args, stdout, stderr) int + commands
internal/<domain>/     # business logic, no flag parsing
```

`main` parses nothing and decides nothing. `run` is pure-ish and testable with buffers.

### 2. Choose the flag library

| Library | Use when | Cost |
| --- | --- | --- |
| stdlib `flag` | Small tool, few flags, no subcommands | No GNU-style long/short grouping; flags must precede positional args |
| `cobra` | Many subcommands, shell completion, docs generation | Larger dependency, boilerplate |
| `urfave/cli` | Subcommands with lighter structure | Extra dependency |
| `kong` | Struct-tag based, minimal boilerplate | Struct coupling to CLI |

Start with stdlib; adopt a framework when subcommand count or completion justifies it.

### 3. Implement the verified skeleton

This program compiles, runs, and returns documented exit codes in the repository's validation:

```go
package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"os/signal"
	"syscall"
)

// run is testable: it takes args and writers, and returns an exit code.
func run(ctx context.Context, args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("greet", flag.ContinueOnError)
	fs.SetOutput(stderr)
	name := fs.String("name", "world", "who to greet")
	repeat := fs.Int("repeat", 1, "how many times")
	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2 // usage error
	}
	if *repeat < 1 {
		fmt.Fprintln(stderr, "error: --repeat must be >= 1")
		return 2
	}
	for i := 0; i < *repeat; i++ {
		select {
		case <-ctx.Done():
			fmt.Fprintln(stderr, "interrupted")
			return 130
		default:
		}
		fmt.Fprintf(stdout, "hello, %s\n", *name)
	}
	return 0
}

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	os.Exit(run(ctx, os.Args[1:], os.Stdout, os.Stderr))
}
```

The only `os.Exit` is in `main`. Errors are values until the top.

### 4. Layer configuration

```go
type config struct {
	Endpoint string
	Token    string
	Timeout  time.Duration
}

// precedence: flag > env > file > default; record the source for --print-config
func loadConfig(args []string) (config, error) { ... }
```

Validate once after merging, and provide a `--print-config` (with secrets redacted) for debugging.

### 5. Handle side effects safely

- Compute a plan, show it, then apply (`--dry-run` default for dangerous tools, or explicit `--apply`).
- Write files atomically: temp file in the same directory, `fsync` if durability matters, `os.Rename`.
- Never delete recursively based on user input without containment checks (see `go-security`).
- Honor `ctx` in every long operation, including HTTP calls and file copies.

### 6. Add subcommands without a framework (when small)

```go
switch cmd {
case "get":  return runGet(ctx, args[1:], stdout, stderr)
case "sync": return runSync(ctx, args[1:], stdout, stderr)
default:
    fmt.Fprintf(stderr, "unknown command %q; run 'tool --help'\n", cmd)
    return 2
}
```

### 7. Test the CLI as a function

```go
func TestRun_RepeatValidation(t *testing.T) {
	var out, errOut bytes.Buffer
	code := run(context.Background(), []string{"--repeat", "0"}, &out, &errOut)
	if code != 2 {
		t.Fatalf("exit = %d, want 2", code)
	}
	if !strings.Contains(errOut.String(), "repeat") {
		t.Fatalf("stderr = %q", errOut.String())
	}
	if out.Len() != 0 {
		t.Fatalf("stdout should be empty, got %q", out.String())
	}
}
```

Also test: `--help` exit 0, unknown flag exit 2, cancellation via a cancelled context, and golden files for `--json` output. Keep one black-box test that builds the binary and runs it, if argument parsing quirks matter.

### 8. Release and distribute

- Cross-compile (`GOOS`/`GOARCH`) and publish checksums.
- `goreleaser` for archives, Homebrew tap, Docker images, SBOMs.
- Inject version/commit/date with `-ldflags "-X main.version=..."`.
- Sign release artifacts and document the verification step.
- Provide an install path that does not pipe a remote script into a shell.

## Decision Helpers

| Question | Rule |
| --- | --- |
| Interactive prompt? | Only when stdin is a TTY; `--yes`/`--no-input` for automation. |
| Destructive default? | Never. Require `--force` or confirmation with the exact target echoed. |
| Secret via flag? | Avoid: visible in `ps` and shell history. Prefer env var, stdin, or a file descriptor. |
| Human and machine output? | Human by default; `--json` stable and documented. |
| Config file format? | YAML/TOML/JSON - pick one, validate strictly, reject unknown keys. |
| Exit code for partial success? | Define it (e.g. 3) and document; otherwise 1. |
| Progress output? | stderr only, and suppress when not a TTY. |

## Verification

- `--help`, `--version`, and each subcommand's help work.
- Exit codes match the documented contract (test them).
- stdout clean when piped (`tool --json | jq .` works).
- Ctrl-C during a long operation exits 130 promptly and cleans up.
- Dry-run changes nothing (compare directory checksum).
- Config precedence tested for each source.
- Cross-compiles for every released platform.
- No secrets in output, history, or logs.

## Common Mistakes

- **`log.Fatal`/`os.Exit` scattered** through libraries, making cleanup and testing impossible.
- **Everything in `main()`** with flags parsed after running logic.
- **Writing logs to stdout**, corrupting piped output.
- **Prompts in CI** (hangs forever).
- **Dangerous default** (deleting, overwriting) without confirmation.
- **Inconsistent exit codes**, so scripts cannot distinguish failure classes.
- **Ignoring SIGINT** or leaving partial files behind.
- **Flags after positional args** not supported by stdlib `flag` (document or use a library).
- **Passing secrets as flags.**
- **No `--version`** or a hardcoded one.
- **Reading whole huge files into memory** instead of streaming.
- **Assuming a TTY** for colors or width.

## Security Considerations

- Never log or print tokens; redact config dumps.
- Validate paths from arguments with containment checks; do not follow symlinks blindly.
- When invoking other programs, pass args as a slice, use `--` before user-controlled positionals, and allowlist the executable.
- Treat environment variables, files, and stdin as untrusted input.
- Update mechanisms must verify signatures/checksums; never auto-run downloaded code.
- Least privilege: do not require root when the operation can be scoped; document when it is required.
- Write files with restrictive permissions (0600 for secrets, 0644 for normal output).

## Deliverables

- Tool with thin `main`, testable `run`, and subcommands.
- `--help`/`--version`, documented exit codes and config precedence.
- Tests for exit codes, output streams, cancellation, and dry-run.
- Release configuration and checksums.
- README with install, usage, and examples.

## Completion Criteria

- [ ] `main` is thin; logic is testable without a subprocess.
- [ ] Exit-code contract implemented and tested.
- [ ] stdout/stderr separation verified by piping.
- [ ] Config precedence implemented and documented.
- [ ] Destructive operations confirm or require `--yes`, with `--dry-run`.
- [ ] Context cancellation on SIGINT/SIGTERM exits cleanly.
- [ ] Tests cover help, usage errors, JSON output, and cancellation.
- [ ] Cross-platform build and release artifacts verified.
- [ ] No secrets in flags, output, or logs.
