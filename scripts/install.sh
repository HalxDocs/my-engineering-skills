#!/usr/bin/env bash
# Install Halx Engineering Skills into an agent's skill discovery path.
#
# What it does:
#   1. Validates the source skill tree.
#   2. Copies selected skill directories into the destination, preserving
#      their category layout (never flattening them).
#   3. Records every installed file in .halx-skills-manifest so an uninstall
#      removes only files this installer wrote.
#
# It never overwrites an existing skill directory unless --force is given,
# and it never deletes anything it does not own.

set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
SKILLS_SRC="$REPO_ROOT/skills"
MANIFEST_NAME=".halx-skills-manifest"

TARGET="opencode"
GLOBAL=0
DEST=""
DRY_RUN=0
FORCE=0
UNINSTALL=0
LIST=0
declare -a REQUESTED=()

usage() {
  cat <<'EOF'
Halx Engineering Skills installer

Usage: scripts/install.sh [options]

Targets:
  --target opencode     OpenCode (default). Project: ./.opencode/skills
                        With --global: ${XDG_CONFIG_HOME:-~/.config}/opencode/skills
  --target hermes       Hermes Agent: ~/.hermes/skills
  --target portable     Any Agent Skills-compatible directory (requires --dest)

Selection:
  --skill NAME          Install one skill (repeatable). Default: all skills.
  --all                 Install every skill.
  --list                List available skills and exit.

Destination:
  --dest PATH           Override the destination skills root.
  --global              Use the global OpenCode location (ignored by hermes/portable).

Behaviour:
  --dry-run             Show what would happen; write nothing.
  --force               Overwrite existing skill directories that differ.
  --uninstall           Remove skills recorded in the manifest (respects --skill).
  -h, --help            This help.

Examples:
  ./scripts/install.sh --target opencode
  ./scripts/install.sh --target opencode --global --dry-run
  ./scripts/install.sh --target hermes --skill go-concurrency
  ./scripts/install.sh --target portable --dest /opt/shared-skills --all
  ./scripts/install.sh --target opencode --uninstall
EOF
}

die() { printf 'error: %s\n' "$*" >&2; exit 1; }
info() { printf '%s\n' "$*"; }
warn() { printf 'warning: %s\n' "$*" >&2; }
act() { printf '  [%s] %s\n' "$1" "$2"; }

need() {
  command -v "$1" >/dev/null 2>&1 || die "required command not found: $1"
}

while (($#)); do
  case "$1" in
    --target) [[ $# -ge 2 ]] || die "--target needs a value"; TARGET="$2"; shift 2 ;;
    --dest) [[ $# -ge 2 ]] || die "--dest needs a value"; DEST="$2"; shift 2 ;;
    --skill) [[ $# -ge 2 ]] || die "--skill needs a value"; REQUESTED+=("$2"); shift 2 ;;
    --all) shift ;;
    --global) GLOBAL=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --force) FORCE=1; shift ;;
    --uninstall) UNINSTALL=1; shift ;;
    --list) LIST=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown option: $1 (see --help)" ;;
  esac
done

need find
need sed
need awk
need sort
need diff
need cp
need mkdir

[[ -d "$SKILLS_SRC" ]] || die "skills source not found: $SKILLS_SRC (run from a full checkout)"
[[ -n "$(find "$SKILLS_SRC" -name SKILL.md -print -quit)" ]] || die "no SKILL.md files found under $SKILLS_SRC"

ALL_SKILL_DIRS=()
while IFS= read -r line; do
  [[ -n "$line" ]] && ALL_SKILL_DIRS+=("$line")
done < <(find "$SKILLS_SRC" \( -name '.*' -prune \) -o -name SKILL.md -print | sed 's|/SKILL.md$||' | sort)
((${#ALL_SKILL_DIRS[@]} > 0)) || die "no skills discovered"

skill_id() { basename -- "$1"; }
skill_rel() { local d="$1"; printf '%s' "${d#"$SKILLS_SRC"/}"; }

available_ids() { local d; for d in "${ALL_SKILL_DIRS[@]}"; do skill_id "$d"; done; }

if ((LIST)); then
  info "Available skills in $SKILLS_SRC:"
  for d in "${ALL_SKILL_DIRS[@]}"; do
    printf '  %-40s %s\n' "$(skill_id "$d")" "$(skill_rel "$d")"
  done
  exit 0
fi

# Resolve destination root.
if [[ -z "$DEST" ]]; then
  case "$TARGET" in
    opencode)
      if ((GLOBAL)); then
        DEST="${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills"
      else
        DEST="$PWD/.opencode/skills"
      fi ;;
    hermes) DEST="$HOME/.hermes/skills" ;;
    portable) die "--target portable requires --dest PATH" ;;
    *) die "unknown target '$TARGET' (opencode|hermes|portable)" ;;
  esac
else
  case "$TARGET" in
    opencode|hermes|portable) ;;
    *) die "unknown target '$TARGET' (opencode|hermes|portable)" ;;
  esac
fi

case "$DEST" in
  "/"|"$HOME"|"") die "refusing unsafe destination: '$DEST'" ;;
esac

MANIFEST="$DEST/$MANIFEST_NAME"

# Resolve the selection.
declare -a SELECTED=()
if ((${#REQUESTED[@]} == 0)); then
  SELECTED=("${ALL_SKILL_DIRS[@]}")
else
  for wanted in "${REQUESTED[@]}"; do
    found=""
    for d in "${ALL_SKILL_DIRS[@]}"; do
      if [[ "$(skill_id "$d")" == "$wanted" ]]; then found="$d"; break; fi
    done
    [[ -n "$found" ]] || die "unknown skill '$wanted'. Available: $(available_ids | tr '\n' ' ')"
    SELECTED+=("$found")
  done
fi

selected_ids() { local d; for d in "${SELECTED[@]}"; do skill_id "$d"; printf '\n'; done; }

# Keep manifest entries for skills that are not part of this operation.
filter_manifest() { # $1 = old manifest, $2 = output, ids in $3 (newline)
  local old="$1" out="$2" ids="$3"
  if [[ -f "$old" ]]; then
    awk -F '\t' -v ids="$ids" '
      BEGIN { n = split(ids, a, "\n"); for (i = 1; i <= n; i++) if (a[i] != "") sel[a[i]] = 1 }
      NF >= 2 && !($1 in sel) { print }
    ' "$old" > "$out"
  else
    : > "$out"
  fi
}

apply_manifest() { # $1 = filtered manifest, $2 = new entries
  local base="$1" extra="$2" merged
  merged="$(mktemp)"
  { cat "$base"; [[ -f "$extra" ]] && cat "$extra"; } | LC_ALL=C sort -t $'\t' -k1,1 -k2,2 > "$merged"
  if ((DRY_RUN)); then
    rm -f "$merged"
    return
  fi
  mkdir -p -- "$DEST"
  mv -- "$merged" "$MANIFEST"
}

# ---------------------------------------------------------------- uninstall
if ((UNINSTALL)); then
  [[ -f "$MANIFEST" ]] || die "no manifest at $MANIFEST - nothing this installer owns to remove"
  info "Uninstalling from: $DEST"
  declare -a REMOVE_IDS=()
  if ((${#REQUESTED[@]})); then
    for wanted in "${REQUESTED[@]}"; do REMOVE_IDS+=("$wanted"); done
  fi
  ids_to_remove="$(printf '%s\n' "${REMOVE_IDS[@]:-}" | sed '/^$/d')"
  kept="$(mktemp)"
  removed=0
  while IFS=$'\t' read -r id relpath; do
    [[ -n "${id:-}" && -n "${relpath:-}" ]] || continue
    if [[ -n "$ids_to_remove" ]] && ! grep -qxF -- "$id" <<< "$ids_to_remove"; then
      printf '%s\t%s\n' "$id" "$relpath" >> "$kept"
      continue
    fi
    case "$relpath" in
      /*|..|../*|*/..|*/../*) warn "refusing suspicious manifest path: $relpath"; continue ;;
    esac
    if ((DRY_RUN)); then
      act would-remove "$relpath"
    elif [[ -f "$DEST/$relpath" ]]; then
      rm -f -- "$DEST/$relpath"
      act removed "$relpath"
    fi
    removed=$((removed + 1))
    if ((!DRY_RUN)); then
      dir="$(dirname -- "$DEST/$relpath")"
      while [[ "$dir" == "$DEST"/* ]]; do
        rmdir -- "$dir" 2>/dev/null || break
        dir="$(dirname -- "$dir")"
      done
    fi
  done < "$MANIFEST"

  if ((DRY_RUN)); then
    rm -f "$kept"
    info "Dry run: $removed file(s) would be removed. Manifest unchanged."
  elif [[ -s "$kept" ]]; then
    mv -- "$kept" "$MANIFEST"
    info "Removed $removed file(s); other owned skills remain in $MANIFEST"
  else
    rm -f -- "$kept" "$MANIFEST"
    info "Removed $removed file(s); manifest removed (nothing owned remains)"
  fi
  exit 0
fi

# ------------------------------------------------------------------ install
info "Halx Engineering Skills installer"
info "  source:      $SKILLS_SRC"
info "  destination: $DEST"
((DRY_RUN)) && info "  mode:        dry run (nothing will be written)"
info ""

installed=0
updated=0
skipped=0
unchanged=0

base_manifest="$(mktemp)"
new_entries="$(mktemp)"
trap 'rm -f -- "$base_manifest" "$new_entries"' EXIT
filter_manifest "$MANIFEST" "$base_manifest" "$(selected_ids)"

for src in "${SELECTED[@]}"; do
  id="$(skill_id "$src")"
  rel="$(skill_rel "$src")"
  dest="$DEST/$rel"

  if [[ -d "$dest" ]]; then
    if diff -rq -- "$src" "$dest" >/dev/null 2>&1; then      act unchanged "$rel"
      unchanged=$((unchanged + 1))
      # Keep existing ownership entries: an idempotent re-run must not make a
      # later uninstall forget files that are still installed.
      if [[ -f "$MANIFEST" ]]; then
        awk -F '\t' -v id="$id" '$1 == id' "$MANIFEST" >> "$new_entries"
      fi
      continue
    fi
    if ((!FORCE)); then
      warn "exists and differs: $rel (use --force to overwrite)"
      skipped=$((skipped + 1))
      continue
    fi
    if ((DRY_RUN)); then
      act would-overwrite "$rel"
    else
      act overwrote "$rel"
    fi
    updated=$((updated + 1))
  else
    if ((DRY_RUN)); then
      act would-install "$rel"
    else
      act installed "$rel"
    fi
    installed=$((installed + 1))
  fi

  if ((!DRY_RUN)); then
    mkdir -p -- "$dest"
    cp -R -- "$src/." "$dest/"
  fi
  # Record ownership of every file we (re)wrote.
  while IFS= read -r file; do
    printf '%s\t%s\n' "$id" "$rel/$file" >> "$new_entries"
  done < <(cd -- "$src" && find . -type f | sed 's|^\./||' | sort)
done

apply_manifest "$base_manifest" "$new_entries"

info ""
if ((DRY_RUN)); then
  info "Summary (dry run): $installed to install, $updated to overwrite, $unchanged unchanged, $skipped skipped"
  info "Dry run complete. Re-run without --dry-run to apply."
else
  info "Summary: $installed installed, $updated updated, $unchanged unchanged, $skipped skipped"
  if ((skipped)); then
    info "Some skills were skipped to protect existing files. Inspect them before using --force."
  else
    info "Done. Restart or reload your agent if it caches skill discovery."
  fi
fi
