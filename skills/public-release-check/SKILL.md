---
name: public-release-check
description: Stage and inspect original text-only skills before publishing them to a public repository. Use when preparing code, documentation, or a public catalog derived from verified community ideas; not for copying private history or publishing downloaded packages.
---
# Public release check

Prepare a fresh staging directory. Include only the files intentionally prepared for public release, without copying a repository's history, secrets, profiles, work data, recordings, or build cache. Confirm that the destination is the intended public repository, and verify permission before any external write.

Run `python scripts/github_public_guard.py STAGING_DIRECTORY` before uploading. The guard only reads local files. It rejects symlinks, hidden files, unexpected extensions, oversized or non-UTF-8 files, likely credentials, private filesystem paths, and email addresses other than explicitly allowlisted examples. A passing result is not a security guarantee or a substitute for reviewing ownership, attribution, licenses, and the intended audience.

For each community inspiration, retain the canonical public source link and describe the original functionality reproduced; do not copy source code or text without appropriate rights. Record dependency versions and execute offline synthetic tests; reject network access or unnecessary permissions.

Use a single reviewed commit when publishing and verify the actual branch and public repository. Never publish a failed guard. Do not change a private repository's visibility to make a release. Never claim vulnerability-free software.
