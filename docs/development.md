---
title: Development
---

This page is for the people who work on the package: how the project is set
up, which tasks it knows and how a release is cut. If you want to *use* the
package, [getting started](getting-started.md) is the page for you.

## The setup

```bash
git clone https://github.com/jr2804/itu-t-documents.git
cd itu-t-documents
mise dev          # installs the tools and syncs the environment
mise test         # pytest with the 100% coverage gate
```

`mise dev` runs `uv sync -U --dev --all-extras --all-groups`; without
[mise](https://mise.jdx.dev/) the plain `uv sync --dev --all-extras
--all-groups` does the same. The pinned tools of the project live in
`.config/mise/config.toml`, the tasks in `.config/mise/conf.d/`.

[Contributing](contributing.md) describes the conventions of the project, the
quality gates and the pull requests.

## The tasks

| Command | What it does |
|---------|--------------|
| `mise dev` | sync the development dependencies |
| `mise test` | pytest with the 100% coverage gate |
| `mise lint` | ruff, with the fixes applied |
| `mise typecheck` | ty, the static type checker |
| `mise spell` | codespell over the source and the tests |
| `mise format` | reorder, format and sort the imports |
| `mise format-md` | reformat the Markdown with rumdl |
| `mise docs` | build the documentation site |
| `mise version` | print the version the build backend resolves |
| `mise all` | test, lint, spell, format, format-md and docs, in one pass |

## The version and the releases

The version of the package is a [CalVer](https://calver.org/) version —
`YYYY.MM.N`, e.g. `2026.11.1` — and it is derived from the git tag, never
written into `pyproject.toml`.

Every push to `main` is a release: the workflow tags the commit with the next
CalVer version, builds the artifacts and publishes them to PyPI as
`itu-t-documents`. A commit whose message carries `[skip release]` is not
tagged and not published, so a change that does not touch the package does
not release it. The whole procedure is documented in
[the release guide](release.md).

## The documentation site

The site is built by [zensical](https://github.com/jr2804/zensical) and
published on GitHub Pages by the workflow `.github/workflows/docs.yml` on
every push to `main`. It lives at
<https://jr2804.github.io/itu-t-documents/>.

## Built with

| Layer | Tool | Purpose |
|-------|------|---------|
| Package manager | [uv](https://docs.astral.sh/uv/) | Fast installs, deterministic lockfile |
| Task runner | [mise](https://mise.jdx.dev/) | DAG-based tasks, tool version management |
| Linter + formatter | [ruff](https://docs.astral.sh/ruff/) | Single-binary code quality |
| Type checker | [ty](https://github.com/google/ty) | Strict type checking |
| Testing | [pytest](https://pytest.org/) | Test framework with 100% coverage gate |
| CLI | [Cyclopts](https://cyclopts.readthedocs.io/) | Type-driven CLI parsing and shell completion |
| HTTP | [httpx](https://www.python-httpx.org/) | HTTP client with the TIES session |
| HTTP cache | [hishel](https://hishel.com/) | RFC 9111 compliant response cache |
| Database | [SQLModel](https://sqlmodel.tiangolo.com/) | Typed SQLite metadata store |
| Settings | [pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) | Layered configuration |
| Parsing | [lxml](https://lxml.de/) | HTML parser for the ITU-T pages |
| MCP | [FastMCP](https://gofastmcp.com/) | Model Context Protocol server |
| Spell check | [codespell](https://github.com/codespell-project/codespell) | Code and doc spell checking |
| Documentation | [Zensical](https://github.com/zensical/zensical) | MkDocs Material with executable examples |
| Versioning | [uv-dynamic-versioning](https://github.com/ninoseki/uv-dynamic-versioning) | Git tag-based versioning |
| Hooks | [pre-commit](https://pre-commit.com/) | Automated quality gate |
