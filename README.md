<div align="center">

<picture>
  <source media="(max-width: 700px)" srcset="./assets/hero-mobile.svg" />
  <img src="./assets/hero.svg" width="100%" alt="Field notes masthead: Hasnaat Hussain, AI/ML engineer, with the year's contributions drawn as a square-root plot." />
</picture>

<p>
  <a href="https://hasnaat.vercel.app"><img src="./assets/links/portfolio.svg" height="36" alt="Portfolio" /></a>
  <a href="https://www.linkedin.com/in/hasnaathussain"><img src="./assets/links/linkedin.svg" height="36" alt="LinkedIn" /></a>
  <a href="https://github.com/Hasnaathussain?tab=repositories"><img src="./assets/links/projects.svg" height="36" alt="Repositories" /></a>
  <a href="mailto:hasnaat.hussain.2@gmail.com"><img src="./assets/links/email.svg" height="36" alt="Email" /></a>
</p>

<img src="./assets/neofetch.svg" width="100%" alt="Operator specimen: an ASCII portrait and printed specifications. 1,107 contributions, 33 merged upstream pull requests, 20 open, 68 public repositories." />

</div>

<br />

I build and debug the layer underneath AI products: agent tooling, model integrations, and the execution paths they quietly depend on. My work starts with a reproducible failure and ends with a focused fix, a test, and one less sharp edge for the next person.

## 01 · practice

- **Agent infrastructure** — building [productionos](https://github.com/Hasnaathussain/productionos), evidence-driven guardrails for AI coding agents.
- **Upstream fixes** — 33 merged pull requests across featrs, Pydantic AI, MLflow, DataFusion, Ultralytics, Plotly.js, SQLGlot, dprint, Foundry and 1MCP.
- **Data correctness** — making [featrs](https://github.com/featrs/featrs) fail closed on the messy edges: preprocessing, imputers, time series, feature selection.

## 02 · merged upstream

| Project | Pull request | What changed |
| --- | --- | --- |
| [featrs/featrs](https://github.com/featrs/featrs) | [12 fixes](https://github.com/featrs/featrs/pulls?q=is%3Apr+author%3AHasnaathussain+is%3Amerged) | Data-quality, preprocessing and time-series edge cases |
| [pydantic/pydantic-ai](https://github.com/pydantic/pydantic-ai) | [`#6098`](https://github.com/pydantic/pydantic-ai/pull/6098) | Bedrock tool results with co-located attachments |
| [mlflow/mlflow](https://github.com/mlflow/mlflow) | [`#25807`](https://github.com/mlflow/mlflow/pull/25807) | Strands autologging with foreign OpenTelemetry spans |
| [apache/datafusion](https://github.com/apache/datafusion) | [`#24484`](https://github.com/apache/datafusion/pull/24484) | `CASE` evaluation for custom physical expressions |
| [ultralytics/ultralytics](https://github.com/ultralytics/ultralytics) | [`#25153`](https://github.com/ultralytics/ultralytics/pull/25153) | RT-DETR `max_det` in export and validation |
| [tobymao/sqlglot](https://github.com/tobymao/sqlglot) | [`#7807`](https://github.com/tobymao/sqlglot/pull/7807) | Parenthesized SQLite tuple parsing |
| [plotly/plotly.js](https://github.com/plotly/plotly.js) | [`#7768`](https://github.com/plotly/plotly.js/pull/7768) | Exponent formatting for small tick values |
| [1mcp-app/agent](https://github.com/1mcp-app/agent) | [`#557`](https://github.com/1mcp-app/agent/pull/557) | Protocol-era-aware conformance checks |
| [dprint/dprint](https://github.com/dprint/dprint) | [`#1532`](https://github.com/dprint/dprint/pull/1532) | Markdown YAML front matter, documented |
| [foundry-rs/foundry](https://github.com/foundry-rs/foundry) | [`#18660`](https://github.com/foundry-rs/foundry/pull/18660) | Anvil forked-log keys by `Filter` |

## 03 · in review

<details>
<summary><b>20 open upstream pull requests</b> · waiting on maintainers</summary>

| Project | Pull request | What it does |
| --- | --- | --- |
| [apache/datafusion](https://github.com/apache/datafusion) | [`#27828`](https://github.com/apache/datafusion/pull/27828) | test: verify final grouping-set aggregation spills |
| [apache/datafusion](https://github.com/apache/datafusion) | [`#27675`](https://github.com/apache/datafusion/pull/27675) | test: cover the filter pushdown join guard |
| [paradigmxyz/reth](https://github.com/paradigmxyz/reth) | [`#28655`](https://github.com/paradigmxyz/reth/pull/28655) | fix(rpc): reject conflicting simulation lists |
| [dprint/dprint-plugin-markdown](https://github.com/dprint/dprint-plugin-markdown) | [`#364`](https://github.com/dprint/dprint-plugin-markdown/pull/364) | fix: preserve YAML whitespace in front matter |
| [featrs/featrs](https://github.com/featrs/featrs) | [`#532`](https://github.com/featrs/featrs/pull/532) | fix(scalers): keep AutoScaler strategy stable at large magnitudes |
| [featrs/featrs](https://github.com/featrs/featrs) | [`#490`](https://github.com/featrs/featrs/pull/490) | fix(imputer): validate AutoImputer thresholds at fit |
| [pandas-dev/pandas](https://github.com/pandas-dev/pandas) | [`#66209`](https://github.com/pandas-dev/pandas/pull/66209) | BUG: resampling with CustomBusinessDay and closed='right' |

</details>

## 04 · selected work

| Project | Why it exists |
| --- | --- |
| [productionos](https://github.com/Hasnaathussain/productionos) | Evidence-driven production engineering for AI coding agents. |
| [nn_inference](https://github.com/Hasnaathussain/nn_inference) | C++17 ONNX CPU runtime with SIMD GEMM and activation memory planning. |
| [OmniChat Showcase](https://github.com/Hasnaathussain/OmniChat-Showcase) | A CPU-first multimodal RAG assistant, documented as a sanitized case study. |
| [change-order-extractor](https://github.com/Hasnaathussain/change-order-extractor) | PDF and text extraction with source evidence, confidence scores and review decisions. |

<br />

<div align="center">

<img src="./assets/snake.svg" width="100%" alt="Contribution register: the last year drawn as a printed grid, with an ink snake and a vermilion head. 1,107 contributions, longest streak 20 days." />

<sub>
  reproduce the failure · understand the system · leave a regression test
</sub>

<br /><br />

<sub>field notes · set in Palatino &amp; mono · drawn from live GitHub data · <a href="https://github.com/Hasnaathussain/Hasnaathussain">source</a></sub>

</div>

<!-- printed on the internet. not available in print. -->
