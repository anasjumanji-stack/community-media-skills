---
name: community-idea-review
description: Deduplicate explicit public GitHub repository links from a community source and create a review queue for safe, independently rebuilt ideas. Use for cataloging candidate tools, not fetching private communities, licensing approval, or automatic installation.
---
# Community idea review

Receive an explicit list of publicly shared links from an authorized source. Run `python scripts/catalog.py INPUT_JSON` to normalize GitHub repository identities. It makes no network requests and does not follow redirects.

For each unique candidate, consult its official repository and the precise license, dependencies, hardware, commercial-use restrictions, maintenance and security requirements. Keep unresolved cases pending; exclude irrelevant, unsafe or costly tools. The queue itself is not a rights determination.

Rebuild an applicable idea independently in a small scope, test using synthetic or authorized materials, and measure what improves. Preserve the official source link and disclose which functionality was actually implemented rather than promising feature parity. Never redistribute unknown code, models, media or secrets. Save review outcomes separately from the input and do not automatically run anything from the source.
