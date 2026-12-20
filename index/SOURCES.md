# Sources, companions and license boundaries

The index was compiled on 2026-12-20 from primary sources reachable at that time.

## How facts in the index were obtained

- **GitHub repos** - resolved with the GitHub REST API through the authenticated `gh` CLI:
  `gh api repos/<owner>/<repo>`. Stars, archive flag, last push and license are the values returned on
  the verification date and are stored in `link-check.json`.
- **arXiv reports and papers** - each arXiv ID was checked by title against the arXiv API before it was
  listed.
- **Hugging Face datasets** - dataset URLs were checked against the Hugging Face API (HTTP 200).
- **Web research** - a Parallel-pinned search tool and direct page fetches were used to find candidate
  resources and reports; only entries whose final link resolved are kept.

Verification is a point-in-time snapshot. Stars drift daily; the README table carries the 2026-12-20
stamp and `python index/build_lists.py --refresh` re-checks the links.

## Companion indexes (cited, not copied)

These live outside this repository and are not vendored here. Follow each project's own license.

- **pretrain-index** - https://github.com/Sudhendra/pretrain-index - a Markdown-first index of pretraining
  techniques, frontier-lab dossiers, and composed milestone recipes. License: CC0 1.0. Useful for the
  how-and-why behind the pretraining entries.
- **Empero Intelligence Archive** - https://github.com/empero-org/intelligence-archive - consolidated
  research notes on selected training, optimization, interpretability and serving topics.
  License: MITNC-1.0 (a non-OSI, discriminatory license). Reference only: no content from that
  repository is included in this index.

## What is deliberately not here

- Any content copied or adapted from the Empero Intelligence Archive (MITNC-1.0).
- Unverified repositories, guessed URLs, or dead links.
- Inference-only tooling, except where it ships training recipes.
- Weights, checkpoints and model artifacts.

## License

Documentation and scripts in this directory follow the repository's Apache-2.0 license. The index data
(the tables in `README.md`, `entries.json`, `link-check.json`) is CC0-1.0; see `LICENSE-DATA`.
