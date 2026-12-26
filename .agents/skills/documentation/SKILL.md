---
name: documentation
description: Documentation standards for docs/ and the zensical site built from mkdocs.yml — semantic line breaks, mermaid diagrams, Next steps grid cards on user pages, link-don't-duplicate, walkthroughs with guide blocks, and the strict build that fails on broken links and anchors. Use when writing or updating any user guide, developer guide, forecaster page, or walkthrough, or the README.
---

# Documentation standards

## Building

The site is built by [zensical](https://zensical.org/), which reads `mkdocs.yml`:

```bash
uv run zensical serve   # live preview
uv run check docs       # what CI runs
```

**The build fails on a broken link or anchor**, as `mkdocs.yml` sets `strict: true`.
External links are not checked.
Add a new page to the `nav` in `mkdocs.yml`.

`uv run check --fix` formats Markdown.

## Writing

- One sentence per line ([semantic line breaks](https://sembr.org/)); never wrap by column count.
- Sentence case for every new heading.
- American English, in short sentences that someone who isn't a native speaker can follow.
- Backticks for file paths, names, and field keys.
- Describe things as they are, never what they used to be.

## Match the audience

- **The user guide** is about what someone sees and does in Home Assistant. Leave out how it is implemented.
- **The developer guide** is about the design and the reasons for it. Leave out what the code says already.

## Link, don't duplicate

- `docs/user-guide/configuration.md` explains every setting. Other pages link to it.
- Link to a source file rather than reproducing code or long lists of files.
- Link to the [Home Assistant documentation](https://www.home-assistant.io/docs/) for what isn't particular to HAFO.
- Only the overview of forecasters lists them all. The `forecasters` skill has the rules for the page of one.
- Give numbers for accuracy or speed only when they were measured, and say on what.

## Walkthroughs

A page in `docs/walkthroughs/` has blocks of steps that run in a real Home Assistant, which takes its screenshots.
[Testing](../../../docs/developer-guide/testing.md#walkthroughs) explains how to write and run them.
Recommend the same forecaster as the setup form does, so that someone who follows one gets the best forecast.

## Diagrams

Use mermaid: flowcharts for data flow, XY charts for time series.
Don't set colors, as they wouldn't follow the theme.

## Next steps

User-facing pages end with a `## Next steps` section of Material grid cards:

```markdown
## Next steps

<div class="grid cards" markdown>

- :material-cog:{ .lg .middle } **Configuration**

    ---

    Set up a forecast, and write equations for its outputs.

    [:material-arrow-right: Configuration](../configuration.md)

</div>
```
