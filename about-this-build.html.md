# About this build

This documentation was built on **2026-12-24 05:08 UTC** from commit d69aaf5 on branch main, for **artful 0.0.23** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | d69aaf54f4d3573219b153b22a5d2070c4692083 |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/reeleehq/artful       |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | reeleehq/artful                                                               |
| Run          | 51514784490                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | d69aaf54f4d3573219b153b22a5d2070c4692083 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.32  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                           |
|---------------|---------------------------|
| theme         | auto (Sphinx theme furo)  |
| accent        | #5e4698                   |
| api_generator | autosummary               |
| ignore        | tests/, scrap/, examples/ |
| agent_outputs | true                      |
| aggregates    | md                        |
| ai_artifacts  | true                      |

## Package on PyPI

Latest release: 0.0.23, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/reeleehq/artful && cd artful
git checkout d69aaf54f4d3573219b153b22a5d2070c4692083
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
