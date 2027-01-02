# Security

Siraj Senses is alpha, local-first software. The server binds
localhost only, voice cloning requires a consent record, and every
upstream is source-audited before it is trusted
(`docs/AUDIT.md`).

## Supported versions

Only the latest release line and `main` receive security fixes.
There is no PyPI release yet, so report against the exact commit
you tested.

| Version | Supported |
| --- | --- |
| 0.14.x / `main` | Yes |
| Older | No |

## Reporting a vulnerability

Do **not** open a public issue for a security problem. Private
vulnerability reporting is enabled on this repo — use it:

https://github.com/badrafinds/siraj-senses/security/advisories/new

Include the commit or version, the affected sense or tool, the
smallest input that reproduces it, and what you expected instead.
Remove secrets, tokens, and private documents from the report;
document reading is local-files-only by design, and a report
should never need real credentials to prove a flaw.

There is no support SLA. A confirmed report gets a fix on `main`
and credit in the changelog, unless you ask not to be named.
Please give a fix a chance to land before disclosing publicly.
