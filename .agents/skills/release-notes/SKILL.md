---
name: release-notes
description: Generate structured release notes from the pull requests between two versions, split into user-facing and developer-facing changes. Use when preparing a GitHub release or when asked for a changelog.
---

# Release notes

Generate release notes for a HAFO release.

## Process

1. **Gather context**: Identify the version being released and the previous version to compare against
2. **Collect PR information**: Pull requests are squash merged with the PR number in the subject, so `git log --oneline <previous-tag>..<target>` lists them (tags look like `v0.1.1`); GitHub's auto-generated release notes give the same list with authors
3. **Analyze key PRs**: For major features, examine PR descriptions and file changes to understand the scope and user impact
4. **Categorize changes**: Group into user-facing vs. developer-facing, features vs. fixes vs. improvements

## Output structure

Use this structure for the release notes:

### Highlights

- 2-4 bullet points with emoji icons summarizing the most impactful changes
- Focus on what users will experience and benefit from
- Describe outcomes, not implementation details (e.g., "forecasts know the weather" not "inputs are lists of equations")
- If there are significant developer-facing changes, add a separate **Developer highlights** subsection within Developer-facing changes

### Breaking changes

- Include only when there are any, immediately after Highlights and before User-facing changes
- Use ⚠️ emoji in section header for visibility
- Clearly describe what changed and why it might affect users
- Provide migration instructions: what users need to do to adapt
- Be specific about entity names, attributes, API changes, or configuration format changes
- Compare with the previous release, not with what was on `main` in between: something that was never released can't break

### User-facing changes

- **New features**: Visible functionality users can interact with
- **Configuration improvements**: UX/workflow improvements
- **Bug fixes**: Issues that affected users

### Developer-facing changes

- **Developer highlights**: Major architectural achievements that developers will appreciate (optional, only for significant changes)
- **Architecture**: Internal refactors, performance improvements, structural changes
- **Schema and API changes**: Changes to internal systems developers work with
- **Testing and documentation**: Improvements to developer experience

### Contributors

- List all contributors with GitHub handles
- Highlight first-time contributors with 🎉

### Full changelog

- Include the complete list of PRs with links
- Use GitHub's auto-generated format with PR numbers and author attributions

## Guidelines

- User-facing changes come before developer-facing changes
- Most important changes appear first within each section
- Include PR numbers as references (e.g., #50)
- Give a number for accuracy only with what it was measured on, as the scores come from the sensors of one home
- Check each claim against the code or the documentation, as a pull request's description can be out of date
- Link to the page of the documentation that explains a highlight
- Be specific about what changed, not just that something changed
- **Highlights must describe user benefits, not implementation**: Users care that a forecast is closer, not which algorithm found it
- **Breaking changes go at the top**: If there are breaking changes, they must appear immediately after Highlights so users see them first
- Implementation details belong in Developer-Facing Changes where developers can appreciate them
- Output as a markdown file ready to paste into GitHub releases

## Release candidates

Start the notes of a release candidate with a warning, which says what going back takes:

```markdown
> [!WARNING]
> **This is a release candidate.** Back up your Home Assistant configuration before you install it.
> 0.2.0 migrates your forecasts to a new format that 0.1.x cannot read, so going back to 0.1.1 means restoring that backup.
```

- The first candidate covers everything since the last release.
- A later one covers what changed since the candidate before it, and links to the notes of the first.
- The release itself covers everything since the last release again.

## Publishing

Save the notes as a draft, and leave publishing it to a maintainer:

```bash
gh release create v0.2.0rc1 --draft --prerelease --target main --title v0.2.0rc1 --notes-file notes.md
```

Its tag has to match the version in the project, which the `update-version` skill changes.
A release that isn't a candidate goes without `--prerelease`.
