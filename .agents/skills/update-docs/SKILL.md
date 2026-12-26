---
name: update-docs
description: Update documentation to match the code changes on the current branch. Use after implementing a feature or refactor, when asked to update the docs, or when a change affects the user guide, a forecaster's page, a walkthrough, the developer guide, the README, or a skill.
---

# Update documentation based on branch changes

## Step 1: find out what changed

Compare the branch with `git diff origin/main...HEAD`, and sort the changes into what users see, what developers work with, and what neither notices.

## Step 2: update the pages it affects

| Change                                  | Where                                                        |
| --------------------------------------- | ------------------------------------------------------------ |
| A setting, or what an input can read    | `docs/user-guide/configuration.md`                           |
| How a forecaster works, or a new one    | Its page and the overview in `docs/user-guide/forecasters/`  |
| The form                                | The walkthroughs, whose steps fail when they no longer match |
| An error or something that goes wrong   | `docs/user-guide/troubleshooting.md`                         |
| A new module, or what one is for        | `docs/developer-guide/architecture.md`                       |
| Commands, tests or tools                | `docs/developer-guide/setup.md` and `testing.md`             |
| What HAFO can do                        | `README.md` and `docs/index.md`                              |
| A convention, or what a skill describes | The skill, in the same change                                |

Search `docs/` and `.agents/skills/` for the names of what changed or went away.

- Describe the new behavior, not the change. What changed belongs in the release notes.
- Remove what is about something that no longer exists.

The `documentation` skill has the standards for writing.

## Step 3: check

- Run `uv run check --fix`, which formats the pages and fails on a broken link.
- Run `uv run check guide` when a walkthrough or the form changed.
- Read each changed page from the top, the way someone who knows nothing about the change would.

Summarize which pages changed, and anything that still needs a person to look at it.
