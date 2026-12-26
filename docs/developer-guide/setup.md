# Development Setup

How to set up your development environment for HAFO.

## Prerequisites

- **Python 3.13+**
- **[uv](https://github.com/astral-sh/uv)** - Python package manager
- **Node.js** - For Prettier formatting
- **Git** - Version control

## Setup Steps

### 1. Clone the Repository

```bash
git clone https://github.com/hass-energy/hafo.git
cd hafo
```

### 2. Install Python Dependencies

```bash
uv sync --dev
```

This installs all development dependencies including:

- pytest and coverage tools
- Ruff for linting/formatting
- Pyright for type checking
- MkDocs for documentation

### 3. Install Node Dependencies

```bash
npm install
```

This installs Prettier for JSON formatting.

The form's elements have dependencies of their own.
Build them again after changing them, and commit the result:

```bash
cd frontend/hafo-selectors
npm ci
npm run build
```

### 4. Verify Setup

Run every check that CI runs, except those that need GitHub or a browser:

```bash
uv run check
```

[Testing](testing.md#running-the-checks) has more about it.

## IDE Setup

### VS Code (Recommended)

Install these extensions:

- **Python** - Python language support
- **Pylance** - Python language server
- **Ruff** - Python linting

The repository includes VS Code settings in `.vscode/` for consistent configuration.

### PyCharm

1. Set Python interpreter to the uv virtual environment
2. Enable Ruff for formatting
3. Configure Pyright for type checking

## Development Workflow

1. Create a feature branch: `git checkout -b feature/my-feature`
2. Make changes
3. Run the quick checks as you go: `uv run check --fast`
4. Run all of them, and let them fix the formatting: `uv run check --fix`
5. Commit changes
6. Push and create a pull request
