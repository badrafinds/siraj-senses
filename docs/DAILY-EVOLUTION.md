# Daily evolution

One scheduled task runs every day with a single job: noticeably develop,
enhance and upgrade this repo. Each run must land a real, visible improvement
(feature, adapter completion, tests, docs with substance, performance or
safety hardening), run the test suite, commit and push, and append a dated
entry to CHANGELOG.md. A no-change run is a failed run. Upstream audits are
re-checked when adapters change; no new dependency enters without a source
scan recorded in docs/AUDIT.md.
