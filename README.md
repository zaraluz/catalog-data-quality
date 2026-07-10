# dq_cadastro — Catalog Data Quality Tool

> **Catalog Data Quality Engine** — detects products registered under the wrong category in a retail catalog and suggests the correct one, in a generic and configurable way for any supermarket chain.

An unsupervised anomaly detection tool for product catalogs. It does not rely on a model trained on a specific dataset: **it learns the consistency pattern from whichever catalog it receives**. What transfers between clients is the method, not the vocabulary — which is why it works outside the environment where it was originally developed.

The project has three layers, built incrementally:

1. **Python engine** (`dq_cadastro/`) — the core displacement logic, config-driven, unit-tested.
2. **dbt pipeline** (`dq_cadastro_dbt/`) — the same logic reimplemented as tested, documented SQL models running directly in the data warehouse (Athena).
3. **Streamlit review app** (`app_streamlit/`) — a human-in-the-loop interface where suggestions are approved, corrected, or dismissed, producing a ready-to-apply correction file.

![Architecture overview](docs/architecture.svg)

---

## The core idea: displacement

Instead of asking *"is this word rare in this category?"* (which produces a lot of false positives with brand names and abbreviations), the engine asks *"does this word **belong** to a different category?"*.

For each product, it takes the first word of the description (the product type), finds that word's **home category** — wherever it appears most often across the entire catalog — and, if the product's current category differs from its home, it suggests the change. "Biscuit" dominates the BISCUITS category; when it shows up under PLASTICS, it's out of place.

---

## Why it's generic

| Schema coupling | How the tool handles it |
|---|---|
| Column names vary by ERP | Everything goes through `config.yml` — nothing hardcoded |
| Hierarchy depth varies (3, 4, 5 levels) | `colunas_hierarquia_*` accepts any depth; `nivel_analise` picks the working level |
| Vocabulary changes per retailer | Learned from the catalog itself (unsupervised) |
| Thresholds, stopwords, language | Configurable |
| "Usage-based" categories (e.g. GENERAL USE) | Configurable exclusion list |

---

## 1. Python engine

### Installation

```bash
pip install pandas pyyaml
```

### Command-line usage

```bash
python -m dq_cadastro.cli \
    --config config.yml \
    --produto produto.csv \
    --categoria mercadologico.csv \
    --saida ./resultado
```

Generates in `./resultado/`:
- `sugestoes.csv` — prioritized recategorization list
- `orfaos.csv` — products pointing to a non-existent category
- `inconsistencia_por_categoria.csv` — ranking of the worst categories
- `metricas.txt` — Data Quality KPI summary

### Library usage

```python
import pandas as pd
from dq_cadastro import Config, MotorCadastro

cfg = Config.from_yaml("config.yml")
produto = pd.read_csv("produto.csv")
categoria = pd.read_csv("mercadologico.csv")

res = MotorCadastro(cfg).executar(produto, categoria)

print(res.metricas["taxa_integridade_referencial"])
res.sugestoes.to_csv("sugestoes.csv", index=False)
```

### Configuration

See `config.example.yml`. Key fields:

- **`colunas_hierarquia_produto` / `colunas_hierarquia_categoria`** — the hierarchy columns, from highest to lowest level. Accepts variable depth.
- **`nivel_analise`** — which level to use as "category". `2` is conservative and reliable; deeper levels are more granular but generate more false positives.
- **`home_freq_min` / `home_share_min`** — the two precision "knobs". Higher = more conservative.
- **`categorias_por_uso`** — categories defined by usage rather than product type (e.g. GENERAL USE). Excluded as a suggestion origin.
- **`conectores_composto`** — connector words that signal a compound name (e.g. "OAT-BASED RICE"), flagged with the `revisar_composto` alert.

### Output: `sugestoes.csv` columns

| column | meaning |
|---|---|
| `categoria_atual` | where the product is currently registered |
| `categoria_sugerida` | where it likely should go (the word's home category) |
| `head_word` | first word of the description (product type) |
| `home_freq` | robustness of the home category (how many times the word lives there) |
| `home_share` | confidence (% of occurrences concentrated in the home category) |
| `alerta` | `revisar_composto` when the 2nd word signals a compound name |

Rows are sorted by confidence (highest `home_share` and `home_freq` first).

### Data Quality metrics

- **Referential integrity rate** — % of products with a valid category
- **Inconsistency rate per category** — suspects / total, ranking the worst categories
- **Total suggestions** and how many require compound-name review

### Known limitations (v0.1)

- **Compound names** — the first word can be misleading in compound names (e.g. "oat-based rice" is a cereal, not "oat"). Mitigated by the alert, not eliminated.
- **Homonyms** — same word, different meanings (e.g. nail polish vs. paint).
- **Brand-first descriptions** — when a product is named "BRAND MODEL type" (common in cosmetics), the head word ends up being the brand, not the product type. This is a real, observed limitation — no unsupervised heuristic reaches 100% accuracy alone, which is exactly why the human review step exists.
- **Abbreviated head words** — short/truncated words require manual review.
- Analysis is done at one hierarchy level at a time.

### Testing

The engine is validated with `pytest` against a small synthetic dataset with deliberate edge cases (orphan record, simple displacement, compound-name alert, usage-category exclusion):

```bash
python -m pytest tests/ -v
```

---

## 2. dbt pipeline

Same displacement logic, reimplemented as SQL models running directly against Athena, following the staging → intermediate → marts convention:

- **staging** (`stg_varejinho__produtos`, `stg_varejinho__mercadologicos`) — 1-to-1 with the raw tables, referenced through the `source()` macro (declared in `_sources.yml`); only whitespace trimming and primary key renaming, no business logic.
- **intermediate** (`int_produtos_categorizados`, `int_head_words_agregados`, `int_head_words_ranqueados`, `int_categorias_mapeadas`) — category resolution, tokenization, word frequency per category, home-category detection via window functions, and department (level-1) name lookup. Materialized as `ephemeral`: compiled inline into the mart, never built as their own table/view, so intermediate logic stays out of the schema end users query.
- **marts** (`mart_sugestoes`) — the final, business-ready suggestion table.

### Setup

Requires `dbt-core` and the Athena adapter:

```bash
pip install dbt-core dbt-athena-community
```

dbt keeps warehouse credentials out of the project, in a `profiles.yml` file that lives outside the repo (`~/.dbt/profiles.yml`), so it's never committed. Minimal example for this project:

```yaml
dq_cadastro:
  target: dev
  outputs:
    dev:
      type: athena
      s3_staging_dir: s3://your-bucket/athena-results/
      region_name: your-region
      database: awsdatacatalog
      schema: varejinho
      work_group: primary
      aws_profile_name: default
      threads: 4
```

### From pandas to SQL: the same logic, two engines

The dbt pipeline isn't a rewrite from scratch — it's the exact same displacement logic from `engine.py`, expressed as SQL instead of pandas. The key translation is the "home category" step:

- In Python: `freq.groupby("head_word")["freq_cat"].idxmax()` picks the row with the highest frequency for each word.
- In SQL (`int_head_words_ranqueados.sql`): a window function does the same job —

```sql
row_number() over (
    partition by head_word
    order by freq_cat desc
) as posicao
-- ... where posicao = 1
```

`partition by head_word` groups the calculation per word without collapsing rows (unlike `group by`, which would merge them), and `row_number()` ranks each category inside that group — rank 1 is the winner. Having a Python engine with a known-correct output made it possible to validate the SQL rewrite against real numbers, not just "it ran without errors" (see the simplification note below, found by exactly that kind of check).

### Data tests

- `unique` / `not_null` on `stg_varejinho__produtos.produto_id` and `mart_sugestoes.id`
- `accepted_values` on `alerta`
- a custom test asserting no suggestion originates from a usage-based category

```bash
cd dq_cadastro_dbt
dbt run
dbt test
dbt docs generate
dbt docs serve
```

Lineage graph, generated automatically from the models' `ref()` calls:

![dbt lineage graph](docs/lineage_graph.png)

### A known, documented simplification

The dbt pipeline identifies categories by **name**, not by the raw hierarchy code (unlike the Python engine, which uses the code). If two different category codes happen to share the same name in the catalog (this happened for real with a "FISH MARKET" category during validation), the dbt version merges them, slightly under-counting inconsistency (~0.04% difference observed against the Python engine's output on the same real dataset). Documented here rather than silently fixed, since it's a legitimate design trade-off, not a bug.

---

## 3. Streamlit review app

A human-in-the-loop interface (`app_streamlit/app.py`) that:

- Loads `mart_sugestoes` live from Athena.
- Lets a reviewer, per row or in bulk (filtered by department/category/alert), **approve** the suggestion, **manually correct** it (dropdown of real categories), or **keep the current category** (dismiss the suggestion).
- Persists decisions locally (`decisoes.csv`), so a review session can be resumed later.
- Exports an Excel file with only the approved/corrected rows — ready to be applied to the source system.

```bash
cd app_streamlit
streamlit run app.py
```

![Streamlit review interface](docs/streamlit_review.png)

---

## Roadmap

- [x] Displacement logic validated against Athena (displacement, orphans, vocabulary)
- [x] Config-driven Python engine, variable hierarchy depth
- [x] Validated against the real catalog (74k products)
- [x] Full dbt pipeline (staging → intermediate → marts) with automated tests and generated docs
- [x] Streamlit review interface with bulk actions and correction export
- [ ] Duplicate-record and dead-record detection
- [ ] Homonym disambiguation via context / embeddings
- [ ] Package as an installable library (`pip install dq-cadastro`)

---

## Stack

Python · Pandas · dbt-core · dbt-athena · AWS (Athena, S3) · awswrangler · YAML · SQL (Trino) · Streamlit

---

*Portfolio anchor project. Built from a real supermarket retail case, generalized to work with any product catalog.*
