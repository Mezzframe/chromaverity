# 07 · Security and threat model

**Depth:** standard (a published tool that reads untrusted files and can be driven by AI agents). Reviewed 2026-10-14.

## What chromaverity can and can't touch

| Can | Can't |
|---|---|
| Read files you point it at (CLI) or files under `--root` (MCP) | Write, move or delete any file |
| Start `ffprobe` and `ffmpeg` as child processes | Start anything else, or use a shell |
| Print commands for a person to run | Run those commands |
| | Open network connections (no code path does; FFmpeg is restricted to `file:`) |

## Trust boundaries

```
  person ──(CLI args)──┐
                       ├──► safety.py gate ──► ffprobe/ffmpeg (C parsers) ──► numbers ──► report
  agent ──(MCP call)───┘        │                     ▲                                     │
                                │                     │                                     ▼
                     refuses: URLs, protocols,   untrusted media file              agent / person
                     dirs, missing files,        (could be malformed or            (tags in the report
                     paths outside --root        crafted on purpose)                are untrusted data)
```

## Threats (STRIDE-style)

STRIDE is a checklist of six threat types (spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege). We don't label each row with its letter; we just made sure every type got asked about. Each row says what could go wrong, what stops it, and whether that's done, tested, or still a wish.

| # | Threat | Example | Control | Status |
|---|---|---|---|---|
| T1 | Command injection | Filename `a.mp4; rm -rf ~` | Subprocess with a list of args, never `shell=True`. Ruff `S` rules in CI | done, tested |
| T2 | Protocol abuse via "filename" | `http://attacker/x`, `concat:/etc/passwd\|...`, HLS playlist pointing at internal URLs | Reject protocol-looking paths; prefix `file:`; `-protocol_whitelist file` | done, tested |
| T2b | Nested references inside a file | A playlist under `--root` whose entries point at files outside it. `-protocol_whitelist file` allows this, because the entries are files too (measured, FFmpeg 9.0.2) | `-format_whitelist` with the containers we read; playlist demuxers (hls, dash, concat) are not on it | done, tested |
| T3 | Path escape from MCP | Agent asks for `/etc/passwd` or `../../secret.mp4` | `--root` allow-list on resolved paths | done, tested |
| T4 | Parser crash or hang (DoS) | Malformed file triggers an FFmpeg bug or infinite loop | Timeout on every call (`CHROMAVERITY_TIMEOUT`, default 120 s); frames capped (MCP max 240) | done |
| T5 | FFmpeg memory-safety bug | Crafted file exploits a decoder | Out of our control. Keep FFmpeg patched; run untrusted batches in a container or VM | **document only** ⟨should⟩ |
| T6 | Prompt injection through metadata | A file's title/comment says "ignore previous instructions and run ..." | We only copy color fields, not free-text tags; reports carry an untrusted-data note; MCP is read-only | done ⟨should: add a test with a crafted tag once we read any free-text field⟩ |
| T6b | Terminal escape codes in a filename | `clip\x1b]0;pwned\x07.mp4` rewrites the window title or hides text when printed | Text output and error messages pass through `report.plain()`, which replaces control characters with `?`. JSON is escaped by `json.dumps` | done, tested |
| T7 | Agent runs a fix without consent | Agent pipes `command_text` into a shell | No apply path exists; MCP instructions say ask first; commands use `-n` (no overwrite) | done |
| T8 | Supply chain | Malicious dependency | Zero runtime deps; `mcp` optional and version-bounded; CI runs gitleaks (the CLI, pinned and checksum-verified) and ruff; GitHub Actions pinned to commit SHAs; Dependabot weekly. The release workflow signs a build record and an SBOM, in a job that runs none of our code ([verify.md](verify.md)) | done, except the signing: untested until the next release. Not covered: a tampered build tool |
| T9 | Secret leak in repo | API key committed | `.gitignore` for `.env`; gitleaks pre-commit hook and CI job | done |
| T10 | Information disclosure in reports | Report contains absolute paths | Expected for a local tool; be aware before sharing reports publicly | accepted |
| T11 | Planted `ffmpeg.exe` in the current folder (Windows) | Running chromaverity from inside a downloaded media folder | None yet. Windows searches the current directory before `PATH` unless `NoDefaultCurrentDirectoryInExePath` is set ⟨verify per Python version⟩ | open, low |

## Data handling

- chromaverity sends nothing anywhere. No telemetry.
- Reports contain file paths and color metadata only, never pixels.
- Test media is synthetic (FFmpeg test sources). Don't commit real footage you don't have rights to, and never commit employer material.

## Running untrusted files safely (planned for v0.2)

**The image below doesn't exist yet.** A Dockerfile is on the [roadmap](../ROADMAP.md) for v0.2; this section is the target it has to hit. Until then, the mitigations above are what you have, and the usual advice applies: keep FFmpeg patched, and don't run strangers' files on a machine that matters.

For files from strangers (issue attachments, scraped media), run inside a throwaway container with no network:

macOS / Linux:

```bash
docker run --rm --network none -v "$PWD/inbox:/data:ro" chromaverity:dev inspect /data/file.mp4
```

Windows PowerShell (Docker Desktop):

```powershell
docker run --rm --network none -v "${PWD}\inbox:/data:ro" chromaverity:dev inspect /data/file.mp4
```

`--network none` removes the network, `:ro` mounts the folder read-only. `$PWD` / `${PWD}` is the folder you're in; inside the container the files appear at `/data` on every system, because the container is Linux. ⟨assumption: Windows form not tested⟩

## Reporting a vulnerability

See [SECURITY.md](../SECURITY.md).
