# Contributing

Thank you for your interest in contributing to HAFO!

## How to Contribute

### Reporting Bugs

1. Check [existing issues](https://github.com/hass-energy/hafo/issues) first
2. Use the bug report template
3. Include debug logs and steps to reproduce

### Suggesting Features

1. Check existing feature requests
2. Use the feature request template
3. Explain the use case and benefits

### Code Contributions

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Write tests
5. Run `uv run check`, and fix what it reports
6. Submit a pull request

## Development Guidelines

### Code Style

- Follow the existing code patterns
- Use type hints everywhere
- Write docstrings for public functions
- Keep functions focused and small

### Commits

- Use clear, descriptive commit messages
- Reference issues where applicable
- Keep commits atomic and focused

### Pull Requests

- Describe what changed and why
- Link to related issues
- Ensure CI passes
- Respond to review feedback

## Code of Conduct

Be respectful and constructive in all interactions.
We're building something useful for the Home Assistant community.

## Documentation of each version

The site has the documentation of `main` and of each release, and starts with the newest release that isn't a prerelease.
Publishing a release attaches its documentation to it as `docs-<tag>.zip`.
`tools/assemble_docs.py` puts these together each time the site is deployed.
Links without a version, such as those in the README, go to the newest release.
