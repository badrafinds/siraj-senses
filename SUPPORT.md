# Support

Siraj Senses is maintained by Badra Siraj. It is alpha software (see
`pyproject.toml`): local-first multimodal perception for AI agents, with a
fusion layer that says what it does not know instead of guessing.

## Where to go

- **Bug with a reproducible case** — open an issue with the bug-report
  template: version, sense, minimal input, expected vs actual. A failing
  test or a tiny script beats a description. Real bugs found this way get
  fixed and credited (see the contained-OCR tie fix, commit `7322f0b`).
- **Question or idea** — Discussions are enabled on this repo, or use the
  feature-request template. Roadmap and priorities live in issue #1 and
  `ROADMAP.md`.
- **Security issue** — do not open a public issue. Follow `SECURITY.md`.
- **Before asking** — check `README.md`, `docs/ARCHITECTURE.md`,
  `docs/BENCHMARKS.md`, and the numbered scripts in `examples/`
  (fusion, read-back, check digits, identifier repair, escalation).
  Most behaviour questions are answered by a runnable example.

## What helps a fast answer

1. Exact version or commit, Python version, OS.
2. The smallest input that shows the problem, with secrets removed.
3. What the fusion layer returned vs what you expected, and why.

## Honest limits

- No PyPI release yet; install from source, or run the MCP server from
  the public container image `ghcr.io/badrafinds/siraj-senses:0.13.0`
  (listed in the official MCP Registry as
  `io.github.badrafinds/siraj-senses`). The PyPI pending-publisher
  setup is tracked in issue #1.
- No support SLA, no paid support, no hosted service. Fixes land when a
  reproduction proves the bug — that rule is the point of this project.
- Never paste credentials, tokens, or private documents into an issue.
  Document reading is local-files-only by design; keep it that way in
  reports too.
