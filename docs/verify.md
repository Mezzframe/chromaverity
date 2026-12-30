# Checking a release

You can check that a chromaverity file really came from our repo, which commit it was built from, and what's inside it. You don't have to take our word for it.

**This covers v0.1.2 and later.** v0.1.1 never reached PyPI, because its SBOM couldn't be signed. v0.1.0 has only PyPI's own signed record, made when the repo still lived at `Novapakt/chromaverity`.

## What you can check

| Record | Tells you | Stored |
|---|---|---|
| Build record | Which commit and workflow built the file | GitHub |
| SBOM (parts list) | Which Python packages come with it | GitHub |
| Publish record | Which repo and workflow uploaded it | PyPI |

## Do it

You need Python and the [GitHub CLI](https://cli.github.com) (`gh`), signed in with `gh auth login`. The commands are the same on macOS, Windows and Linux. Replace `X.Y.Z` with the version.

**1. Download the file without installing it**
```bash
python -m pip download chromaverity==X.Y.Z --no-deps --dest cv-check
```
`pip download` fetches a package but doesn't install it. `--no-deps` skips anything it depends on, and `--dest` picks the folder.

**2. Check the build record**
```bash
gh attestation verify cv-check/chromaverity-X.Y.Z-py3-none-any.whl --repo Mezzframe/chromaverity --signer-workflow Mezzframe/chromaverity/.github/workflows/release.yml --source-ref refs/tags/vX.Y.Z
```
`--repo` says where the file should come from, `--signer-workflow` which workflow should have signed it, and `--source-ref` which tag it was built from. If any of them is wrong, or one byte of the file changed, the check fails.

**`HTTP 404: Not Found` means there's no signed record for this exact file.** It isn't a network problem. We added one byte to a copy of the v0.1.2 wheel, and that's the answer we got. Treat it as a failed check.

**3. Read the parts list**
```bash
gh attestation verify cv-check/chromaverity-X.Y.Z-py3-none-any.whl --repo Mezzframe/chromaverity --signer-workflow Mezzframe/chromaverity/.github/workflows/release.yml --source-ref refs/tags/vX.Y.Z --predicate-type https://cyclonedx.org/bom --format json --jq ".[].verificationResult.statement.predicate"
```
The first flags are the same as in step 2. `--predicate-type` asks for the SBOM instead of the build record. `--jq` prints only that part of the answer.

**Expect no parts.** chromaverity has no required Python dependencies. FFmpeg isn't listed, because you install it yourself, and neither is the optional `mcp` package.

**4. Check PyPI's record (optional)**
```bash
python -m pip install pypi-attestations
pypi-attestations verify pypi --repository https://github.com/Mezzframe/chromaverity cv-check/chromaverity-X.Y.Z-py3-none-any.whl
```
This checks the file you downloaded in step 1 against the record PyPI holds for it.

## What this doesn't prove

- **That the code is safe or free of bugs.** It shows where a file came from, not whether it's any good.
- **That our build tools were clean.** If one had been tampered with, the record would honestly describe a bad build. We pin the tools we install directly, but not everything they pull in.

If a check fails on a file from PyPI, don't install it, and tell us through [SECURITY.md](../SECURITY.md).
