# Contributing to the AI Training Index

Corrections, additions and removals are welcome as pull requests to `index/`.

## Entry rules

- Put the entry in the matching numbered section: 01 LLM pretraining, 02 post-training fine-tuning and RL,
  03 small / tool-use / workflow LLMs, 04 audio and voice, 05 vision image and video, 06 computer-use
  robotics and action (VLA). Use the subsection that fits, or propose a new subsection.
- One table row per entry, five columns:

  `| Name | Link | Type | What it is (1 line) | Stars |`

- `Type` is one of: Library, Framework, Trainer, Kernel, Tool, Recipe, Dataset, Report, Paper, Benchmark, List.
- `Link` must be a public URL that resolves. GitHub links use the canonical `owner/repo` spelling.
- The description is one factual line, no marketing adjectives.
- `Stars` is the GitHub stargazer count from the verification date, or `-` for a non-GitHub resource.
  Do not invent or round a star count. A maintainer refreshes counts with
  `python index/build_lists.py --refresh`.

## Before opening the PR

1. Edit `index/README.md`.
2. Run `python index/build_lists.py` to rebuild `index/entries.json` from the tables.
3. Run `python index/build_lists.py --check` - it must print OK.
4. If your change is a link fix or new GitHub repo and you have the `gh` CLI authenticated, run
   `python index/build_lists.py --refresh` and include the updated `entries.json` and `link-check.json`.
5. For a new GitHub repo, pin its commit: `python index/snapshot.py --no-readme` updates
   `index/snapshots/manifest.jsonl` and stamps `head_sha` into `entries.json`.

## What is out of scope

- Unverified links, private repositories, paywalled-only reports.
- Content copied from differently licensed compilations (see `SOURCES.md`).
- Inference-only tools (unless the repository ships training code or recipes).
- Stars or download claims that cannot be checked with a command.

By contributing you agree that the data is dedicated under CC0-1.0 and the scripts and prose under
Apache-2.0.
