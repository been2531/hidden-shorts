"""Hidden Systems modular pipeline (topic in -> READY mp4 + metadata out).

Modules (each idempotent, retryable alone, file contracts, status json):
  topic_story -> real_opening -> trace_2d -> render -> qc -> publish
See docs/pipeline.md.
"""
