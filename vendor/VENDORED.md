# Vendored packages

Unmodified copies of three packages from the Apache-2.0 `commerce-agents` reference repo
(https://github.com/anthropics/commerce-agents), commit `fdb88e34c4e414671fc87a5df2018ebe3bf1e81d`.

| Folder here | Source folder in that repo |
|---|---|
| `commerce-common/` | `commerce-common/` |
| `shopping-agent-core/` | `shopping-agent/core/` |
| `shopping-agent-runtime/` | `shopping-agent/runtime-messages-api/` |

Only each package's `pyproject.toml`, `README.md`, and source folder are copied. Its tests,
the demo apps, the examples, the plugin, and the docs are left out.

`LICENSE` is the repo's Apache-2.0 license text.

## Rules

- Do not edit files in this folder. Put changes in `friendly_agent/`.
- To upgrade, re-copy the same three folders from a newer commit and update the commit above.
