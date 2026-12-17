---
name: linux-systems
description: Operate and troubleshoot Linux - processes and signals, disk and memory, load and I/O, networking, systemd, permissions, and hardening.
license: MIT
metadata:
  halx:
    category: devops-sre
    version: 0.1.0
    maturity: reviewed
    tags: [linux, operations, troubleshooting, systemd, processes, networking, permissions, ssh]
    last_reviewed: "2026-12-17"
    references:
      - https://man7.org/linux/man-pages/
      - https://wiki.archlinux.org/title/System_maintenance
      - https://www.kernel.org/doc/html/latest/
---

# Linux Systems

## Mission and Scope

Operate and diagnose Linux servers methodically: observe before acting, understand processes/signals, disk/memory/CPU/IO, networking, systemd services and logs, permissions, limits, and a least-privilege security baseline.

Written for a general-purpose Linux (Debian/Ubuntu, RHEL/Fedora families); command availability varies by distribution.

## When to Use

Use when:

- A server is slow, out of disk, out of memory, or a service will not start.
- You need to read logs, manage services, or investigate a process.
- Setting up a new host or hardening SSH/users.
- A container/host behaves differently than expected.

When not to use:

- Kubernetes-level issues (pair with `kubernetes-production`).
- Application bugs - use the debugging skill after ruling out the host.
- You have no access and need an incident process (`production-incident-response`).

## Required Inputs

- Host access with minimal privilege (read-only first; `sudo` only when needed).
- Distribution and version (`cat /etc/os-release`), kernel (`uname -a`).
- What changed recently (deploys, config, certificates, traffic).
- Monitoring/dashboards if available.
- Whether the host is production (destructive commands forbidden without approval).

## Workflow

### 1. Establish the symptom precisely

```text
Bad:  "the server is slow"
Good: "load average 40 on 4 cores since 10:05, API p99 4 s, no deploys since yesterday"
```

### 2. Observe (read-only)

```bash
uptime; hostname; date -u
free -h; vmstat 1 5
top -b -n1 | head -20            # or htop
df -h; df -i                    # disk space AND inodes
iostat -xz 1 3                  # if sysstat installed
dmesg -T | tail -50             # kernel messages: OOM, disk errors
```

### 3. Triage by resource

| Signal | Check | Common cause |
| --- | --- | --- |
| High load | `vmstat`, `ps aux --sort=-%cpu`, `iostat` | CPU-bound process, I/O wait, runaway threads |
| Memory pressure | `free -h`, `dmesg | grep -i oom`, `ps aux --sort=-%mem` | Leak, cache vs. real usage, OOM killer |
| Disk full | `df -h`, `du -xh / --max-depth=1`, `lsof +L1` | Logs, deleted-but-open files, backups, core dumps |
| Inodes full | `df -i`, `find <dir> -xdev -type f | wc -l` | Millions of small files, sessions, cache |
| I/O saturated | `iostat -xz`, `iotop` | Disk latency, backups, database writes |
| Port in use | `ss -ltnp`, `lsof -i :8080` | Old process, wrong bind address |
| Network issue | `ip addr`, `ip route`, `dig`, `curl -v`, `ss -s`, `traceroute` | DNS, firewall, TLS, MTU |
| Service down | `systemctl status <svc>`, `journalctl -u <svc> -n 100` | Config error, dependency, crash loop |
| Permission denied | `ls -l`, `namei -l <path>`, `id`, `getenforce`/`aa-status` | Ownership, ACL, SELinux/AppArmor |

### 4. Processes and signals

```bash
ps auxf                        # tree of processes
pgrep -af "$PATTERN"
kill -TERM "$PID"              # graceful: the default correct first signal
kill -KILL "$PID"              # last resort: no cleanup, no flush
journalctl -n 200              # logs around the event
```

Rules: SIGTERM first, wait, then SIGKILL only if stuck. Never `kill -9` a database or anything that writes state unless you accept corruption. Zombie processes are reaped by their parent - fix the parent, not the zombie. Investigate a process with `lsof -p`, `/proc/<pid>/status`, `strace -p` (carefully, may slow it).

### 5. Disk and memory

- Disk: find the big consumers (`du -xh /var | sort -h | tail`), check deleted-open files (`lsof +L1`), rotate/prune logs (`journalctl --vacuum-size=1G`), clear old kernels/containers.
- Memory: `free -h` "available" is the meaningful number; page cache is reclaimable. OOM kills leave evidence in `dmesg -T` and `journalctl -k`. A service that grows forever is a leak - restart as mitigation, profile for the cause.

### 6. systemd and logs

```bash
systemctl status my.service
systemctl restart my.service      # after understanding
systemctl cat my.service          # unit definition
systemctl daemon-reload           # after editing a unit
journalctl -u my.service --since "10 min ago" -f
systemctl list-units --failed
```

Timers (`systemctl list-timers`) are the modern cron for services. Check the unit's `ExecStart`, environment, limits (`LimitNOFILE`), and restart policy. Config changes need `daemon-reload` (unit) or a service restart (config).

### 7. Permissions and users

```bash
id; groups
ls -l file; namei -l /path/to/file    # every component
stat file                           # mode, owner, ACLs
getfacl file
sudo -l                             # what may I run
```

Avoid `chmod 777` and `chown -R` on directories you do not own; understand umask; never disable SELinux/AppArmor to fix a permission problem - read the denial (`ausearch -m avc -ts recent`, `journalctl -t audit`).

### 8. Networking

```bash
ip addr; ip route; ss -ltnp; ss -s
dig +short example.com; cat /etc/resolv.conf
curl -v --max-time 10 https://example.com
tcpdump -ni any port 443 -c 20     # needs root, short capture
sudo nft list ruleset             # or iptables -S
```

Check from the inside out: process listening? localhost reachable? interface/route? DNS? firewall? TLS? upstream?

### 9. Act, one change at a time

- Prefer reversible actions (restart vs. reinstall, flag vs. code edit).
- Record what you changed and the result.
- Verify with the same command that showed the symptom.
- Reboot is a last resort, not a diagnosis: it destroys evidence and may hide a recurring problem.

### 10. Harden the host (security baseline)

- Patches applied (`apt upgrade` / `dnf upgrade`), automatic security updates where appropriate.
- SSH: key-only (`PasswordAuthentication no`), no root login, restricted `AllowUsers`/firewall, current ciphers.
- Firewall default-deny inbound (nftables/ufw), only required ports.
- Minimal packages, no unused services.
- `sudo` per-user, not shared root; audit `/var/log/auth.log` or journal.
- Secrets not in shell history or world-readable files; file permissions enforced.
- Monitoring/agents for the host; log shipping.
- SELinux/AppArmor enforcing.
- Containers non-root, read-only where possible.

## Decision Rules

| Situation | Rule |
| --- | --- |
| Service hung | Read logs and status first; restart to mitigate; investigate after. |
| Disk full | Free space safely (logs, caches); find the writer; do not delete unknown data. |
| OOM | Identify the process; cap memory (`MemoryMax` in systemd); fix the leak. |
| High load, low CPU | I/O wait or uninterruptible processes (`ps -eo state,cmd | grep ' D '`). |
| Permission denied | `namei`, ACLs, SELinux - in that order. |
| Network failure | Inside-out: listen -> localhost -> route/DNS -> firewall -> TLS -> upstream. |
| Unknown machine | Snapshot/backup before changes if possible. |
| Production | Change control; no destructive command without approval. |

## Verification

- The original symptom command now shows normal behaviour.
- Logs confirm the service is healthy (`journalctl -u ... -n 50`).
- Resource metrics (disk, memory, load) recovered and stay stable.
- The change is recorded and reproducible.
- No new errors in `dmesg`/journal.
- Security config unchanged unintentionally.

## Common Mistakes

- Rebooting as the first response.
- `kill -9` on stateful services.
- `rm -rf` with a variable that is empty or wrong.
- `chmod -R 777` / disabling SELinux.
- Running everything as root.
- Debugging the app while the disk is full.
- Ignoring inodes.
- Trusting `free` "used" instead of "available".
- Editing a systemd unit without `daemon-reload`.
- Long `tcpdump` on production without a limit.
- `curl | bash` for installing tools.
- Changing several things and not knowing which fixed it.
- Not recording what was done during an incident.

## Security Considerations

Least privilege (`sudo` per command), key-only SSH from a bastion/VPN, default-deny firewall, patched kernel and packages, audited access, and secrets kept out of process lists and shell history. Treat downloaded scripts as untrusted (read before running). Long-lived root shells on production are a liability. Host logs may contain sensitive data - handle with the same care as application data.

## Deliverables

- Symptom statement and evidence.
- Diagnosis with the command output that supports it.
- One change at a time, recorded.
- Verification.
- Hardening checklist status.
- Follow-up if the cause is systemic.

## Completion Criteria

- [ ] Symptom reproduced and quantified.
- [ ] Read-only evidence collected before changes.
- [ ] Correct resource/component identified.
- [ ] Reversible fix applied and verified.
- [ ] No destructive command without approval and backup.
- [ ] Logs and metrics stable afterwards.
- [ ] Change recorded.
- [ ] Host security baseline reviewed.
