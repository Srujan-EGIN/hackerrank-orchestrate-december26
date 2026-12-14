# Creative evidence

Use `CreativeIndex(root)` with the same dataset directory as `EvidenceStore(root)`. Retrieve peers explicitly for peer questions. Call `plan_rollout(evidence, index)` before `analyze_comparisons(evidence, plan)` and `recommendations(plan)`. The lower-level optimizer holds restricted placements unless given approvals.

The development review used Pillow 12.2.0 for stills and FFmpeg from imageio-ffmpeg 0.8.2 for sampled MP4 frames and audio levels. The runtime reads the checked-in annotations with the Python standard library. No video, image, generated campaign plan or credential is embedded in the cache.

Each observation in `observations.json` identifies an asset by dataset-relative path and SHA-256. Video times are milliseconds from the original file start. When segment data exists, only observations inside a reported half-open interval are retained. Without a segment report, an observation describes the source asset only. Engagement rates help propose a test and do not determine the rollout.

For a new or changed file, inspect the supplied artwork or seek to each relevant original-video timestamp. Record observable details, a descriptive tag, and the new digest only after inspection. Recheck applicable placement rules. Audio levels cannot establish spoken claims. The current index does not recognize unseen images automatically.

Run `python -B -m unittest discover -s code` at repository root to verify assets, window filtering and placement behavior.

## Optional interactive visual review

The planner accepts one JPEG, PNG, WebP or browser-decodable MP4 up to 30 MB. It previews a still or samples video at 0%, 50% and 90% of duration, up to one hour. Times are requested seek positions. No audio analysis. After consent /api/vision sends resized JPEGs to Groq qwen/qwen3.8-27b. Review and correct observations before saving. Sample hashes refer to re-encoded frames only. Visual labels can be wrong. The service does not archive the original file. These notes are draft context only and cannot authorize money or change reviewed dataset annotations.
