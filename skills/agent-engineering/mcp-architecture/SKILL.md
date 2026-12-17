---
name: mcp-architecture
description: Design and use Model Context Protocol servers and clients safely - tools, resources, prompts, transports, auth, and trust boundaries.
license: MIT
metadata:
  halx:
    category: agent-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [ai, mcp, model-context-protocol, tools, agents, json-rpc, security]
    last_reviewed: "2026-12-17"
    references:
      - https://modelcontextprotocol.io/
      - https://spec.modelcontextprotocol.io/
      - https://modelcontextprotocol.io/docs/concepts/architecture
---

# MCP Architecture

## Mission and Scope

Understand and apply the Model Context Protocol: how hosts, clients, and servers interact; how to design safe, useful servers (tools, resources, prompts); how a host should treat servers as untrusted; and the security boundaries that decide whether an MCP integration is safe.

The protocol evolves - verify details against <https://spec.modelcontextprotocol.io/> for your version.

## When to Use

Use when:

- Exposing an internal capability (database, ticketing, docs, deploy tooling) to agents via MCP.
- Building an MCP client/host or reviewing one.
- Deciding between an MCP server and a monolithic tool implementation.
- Reviewing the security of an MCP integration ("is it safe to connect this server?").

When not to use:

- A single application with a fixed tool set - direct tool functions may be simpler.
- The question is agent loop/permission design in general (`agent-engineering`).

## Required Inputs

- Protocol version and SDK version in use.
- Transport (stdio local, Streamable HTTP remote).
- The capabilities the server will expose and their side effects.
- Identity/auth model (who is the user, what may the server access).
- Data classification of anything the server can read.

## Concepts

| Term | Meaning |
| --- | --- |
| Host | The application (agent, IDE, desktop app) that owns the user relationship |
| Client | A connector inside the host, one per server connection |
| Server | A process/service exposing context and capabilities |
| Tools | Callable functions the model can invoke (side effects possible) |
| Resources | Readable context identified by URI (files, records) |
| Prompts | Reusable prompt templates exposed by the server |
| Sampling | Server asks the host/model to generate text (client capability) |
| Roots | Filesystem/workspace boundaries the host exposes |
| Elicitation | Server asks the user for input through the host |
| Transport | stdio (local subprocess) or Streamable HTTP (remote) |

Communication is JSON-RPC 2.0 with a capability-negotiation handshake at initialization. Servers declare tools/resources/prompts; the host decides what to expose to the model and what to approve.

## Workflow

### 1. Decide the boundary

MCP makes sense when: the capability is reusable across hosts, maintained by another team, needs isolation (separate process/credentials), or should be discoverable/configured rather than compiled in. It is a distribution mechanism - not a reason to add a service for a two-function tool.

### 2. Design server tools

```json
{
  "name": "get_order",
  "description": "Fetch one order by id. Read-only. Returns status, total, items. Use for existing orders; do not use to create or modify.",
  "inputSchema": {
    "type": "object",
    "properties": { "orderId": { "type": "string", "pattern": "^ord_[A-Za-z0-9]+$" } },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
```

Rules: narrow, typed, bounded; state side effects and when not to use; validate all arguments server-side (the model can send anything); return compact JSON with truncation; errors are actionable text; mutating tools are separate and require explicit approval; never return secrets; rate-limit and time-bound each call.

### 3. Resources and prompts

- Resources: stable URIs (`file://`, `db://`), MIME types, read-only, with access control. Do not expose a resource that leaks another tenant's data.
- Prompts: parameterized templates that the *user* selects - not a channel for the server to inject instructions into the agent.

### 4. Transport and authentication

- stdio: local subprocess - it runs with your user's privileges. Treat it as executing a local binary.
- Streamable HTTP: remote server; use TLS, OAuth-based authorization per the spec, token audience validation, and short-lived tokens.
- The host must know which server each tool came from and display it.
- Servers must not receive more credentials than the task needs.

### 5. Treat every server as untrusted

A server can return malicious content in tool results, resources, or even tool *descriptions*. The host's defences:

- Tool allowlist per server; user consent for enabling a server and for each risky tool.
- Show the server identity and tool description in approval prompts.
- Sandbox the server (container, restricted filesystem, egress allowlist) where possible.
- Never pass host secrets to a server; inject server credentials at the server, not through the model.
- Validate tool arguments in the host before execution when the host has policy (paths, domains).
- Label tool output as untrusted data (`prompt-injection-defense`).
- Re-check the tool list: a server can change its tools after approval ("rug pull") - pin/compare hashes of tool definitions if the host supports it.
- Egress control prevents exfiltration through a compromised server.
- Audit log: server, tool, args (redacted), result size, approval.

### 6. Client/host implementation checklist

Capability negotiation; per-server connection isolation; timeouts and cancellation; progress reporting; bounded result sizes; approval UI; resource limits (how much context a resource can consume); error surfacing; reconnect handling; server crash isolation; token storage in the OS keychain, not config files.

### 7. Test

- Tool schema validation with hostile arguments.
- Server returning injected instructions in a result - the agent must not follow them (canary test).
- Server returning a huge result - truncated.
- Server changing tools between approval and call.
- Auth expiry/reconnect.
- Malformed JSON-RPC / unknown method handling.
- stdio server that crashes - host survives.

## Decision Guide

| Question | Rule |
| --- | --- |
| MCP or direct tools? | MCP for shared/reusable/isolated capabilities; direct for app-specific tight loops. |
| Local or remote? | Local stdio when the capability needs local files/resources; remote HTTP for SaaS and shared services. |
| Auto-approve tools? | Only read-only, sandboxed, non-sensitive ones - and never by default for a new server. |
| Trust a server? | Trust the code you deploy, not the content it returns. |
| One server or many? | Fewer, well-scoped servers; every server is a new attack surface and permission boundary. |
| Resource vs tool? | Resource for passive context the user/model can read; tool for actions. |

## Verification

- Tools validate arguments and reject hostile input.
- Injected instructions in tool results do not change behaviour (canary test).
- Secrets absent from model context and tool outputs.
- Approval required for mutating tools; server identity shown.
- Server sandboxed with restricted egress (where applicable).
- Result sizes bounded; timeouts enforced.
- Auth tokens short-lived and stored securely.
- Audit log present without PII.
- Tool definitions pinned/reviewed after changes.

## Common Mistakes

- Assuming an MCP server is trusted because it is "official" or installed locally.
- Auto-approving every tool from a new server.
- Passing host credentials to third-party servers.
- Unbounded tool results flooding the context.
- No argument validation server-side.
- Mutating tools with no approval.
- Tool descriptions written as marketing, not usage guidance.
- Ignoring tool-list changes after approval.
- Logging prompts/results with secrets.
- Running stdio servers from untrusted packages (arbitrary code with your privileges).

## Security Considerations

MCP turns tool providers into a distributed supply chain. Every server is code with access, and its outputs are untrusted content. Apply least privilege, sandboxing, consent, egress control, and canary tests. The most dangerous combination remains private data access + untrusted content + external communication - break one leg. See `prompt-injection-defense` and the OWASP LLM Top 10.

## Deliverables

- Server tool/resource/prompt inventory with schemas and side effects.
- Transport/auth design.
- Host-side permission and approval model.
- Sandbox and egress configuration.
- Audit logging and result limits.
- Test suite including injection canaries.

## Completion Criteria

- [ ] Capabilities scoped and versioned.
- [ ] Tool schemas typed, bounded, validated server-side.
- [ ] Mutating operations require approval.
- [ ] Server identity visible; permissions per server.
- [ ] Secrets never in model context.
- [ ] Sandbox/egress restrictions for untrusted servers.
- [ ] Result size and timeouts bounded.
- [ ] Injection and hostile-argument tests pass.
- [ ] Audit trail without sensitive data.
