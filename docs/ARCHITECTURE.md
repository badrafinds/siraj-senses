# Architecture

Layers: adapters (lazy, optional, audited) -> SenseEvent (one model) ->
fusion brain (grounding, VAD confirmation, timeline) -> agent / localhost API.
Safety gates sit in front of mouth and server: consent for cloning,
localhost-only bind, path-traversal guard. Core is stdlib-only so the brain
runs anywhere; models are replaceable parts, never the product.
