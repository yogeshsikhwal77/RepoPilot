# Retrieval and Indexing

RepoPilot uses a retrieval-augmented generation (RAG) pipeline to identify source code relevant to a software issue.

The retrieval system combines lexical search, vector similarity and repository graph traversal to provide the Coder with targeted source evidence.

## Retrieval pipeline

```mermaid
flowchart TD
    A[Python Repository] --> B[AST Parsing]
    B --> C[Source Chunks]
    B --> D[Symbol Graph]

    C --> E[BM25 Index]
    C --> F[Vector Index]

    G[Issue Description] --> H[Query Extraction]

    H --> E
    H --> F

    E --> I[Reciprocal Rank Fusion]
    F --> I

    I --> J[Initial Evidence]
    D --> K[Graph Expansion]
    J --> K

    K --> L[Reranking]
    L --> M[Selected Evidence]

    M --> N[Coder]
    M --> O[Test Impact Analysis]
```

## 1. Source code parsing

RepoPilot uses Python's Abstract Syntax Tree (AST) to analyze repository source files.

The parser extracts structural information including:

- Functions and asynchronous functions
- Classes and methods
- Import statements
- Function calls
- Class inheritance
- Source line ranges
- Function signatures and docstrings

Consider the following source code.

```python
from .shipping import shipping_fee


def order_total(prices, discount=0):
    subtotal = sum(prices) - discount
    return subtotal + shipping_fee(subtotal)
```

The parser can identify the `order_total` function, its imported dependency and its call to `shipping_fee`.

This structural information supports both source retrieval and dependency analysis.

**Implementation:** [parser.py](../src/repopilot/indexing/parser.py)

## 2. Code chunking

Source files are divided into smaller, searchable units called chunks.

A chunk retains its original source location so that retrieved evidence can be traced back to the repository.

An illustrative chunk representation:

```json
{
  "id": "orders/shipping.py:1-5",
  "filepath": "orders/shipping.py",
  "start_line": 1,
  "end_line": 5,
  "symbol": "shipping_fee"
}
```

The parser uses source structure and windowed chunking to represent code at a manageable size.

Chunking helps RepoPilot:

- Reduce unnecessary context
- Preserve source locations
- Retrieve individual functions and methods
- Generate edits against specific line ranges

Line-number accuracy is particularly important because the Coder validates proposed edits against retrieved evidence.

## 3. BM25 lexical retrieval

BM25 ranks source chunks according to their relevance to a search query.

It is particularly useful when an issue contains function names, identifiers, filenames or error messages.

For example:

```text
shipping_fee returns an incorrect amount
```

A lexical search can identify chunks containing `shipping_fee` and related terms.

### Scoring principle

The standard BM25 scoring function is:

$$
\operatorname{BM25}(D,Q) =
\sum_{q \in Q}
\operatorname{IDF}(q)
\frac{f(q,D)(k_1+1)}
{f(q,D)+k_1(1-b+b|D|/\operatorname{avgdl})}
$$

Where:

| Symbol | Meaning |
|---|---|
| $D$ | Candidate source chunk |
| $Q$ | Search query |
| $f(q,D)$ | Frequency of a query term in the chunk |
| $\operatorname{IDF}(q)$ | Importance of a term across the indexed collection |
| $\lvert D\rvert$ | Chunk length |
| $\operatorname{avgdl}$ | Average chunk length |
| $k_1$ | Term frequency saturation parameter |
| $b$ | Length normalization parameter |

BM25 gives greater importance to informative terms while limiting the effect of repeated words.

**Implementation:** [bm25.py](../src/repopilot/indexing/bm25.py)

## 4. Vector retrieval

RepoPilot also represents source chunks as numerical vectors.

The implementation supports multiple embedding backends, including feature hashing and an optional sentence-transformer backend.

The standard repair runtime initializes the hashing backend:

```python
get_embedder("hashing")
```

### Feature hashing

The hashing embedder converts code-aware tokens into fixed-dimensional numerical vectors.

Its default representation uses 384 dimensions.

This approach provides a lightweight local retrieval method without requiring a separate embedding model download.

Feature hashing primarily captures token-based similarity. Its ability to understand semantic relationships is more limited than that of learned embedding models.

### Cosine similarity

The vector index compares query and document representations using cosine similarity.

$$
\operatorname{similarity}(q,d) =
\frac{q \cdot d}
{\lVert q \rVert \lVert d \rVert}
$$

The vectors are normalized, allowing similarity to be computed using their dot product.

Higher similarity scores indicate closer vector representations.

**Implementation:** [embedder.py](../src/repopilot/indexing/embedder.py)

## 5. Hybrid retrieval

BM25 and vector retrieval produce independent ranked candidate lists.

Their raw scores use different scales, making direct score addition difficult to interpret.

RepoPilot combines the rankings using weighted Reciprocal Rank Fusion (RRF).

### Reciprocal Rank Fusion

$$
\operatorname{RRF}(d) =
\sum_{i \in R}
\frac{w_i}{k+r_i(d)}
$$

Where:

- $d$ is a candidate source chunk.
- $R$ is the collection of ranked retrieval results.
- $w_i$ is the weight assigned to a ranking.
- $r_i(d)$ is the candidate's rank in that ranking.
- $k$ is a smoothing constant.

A candidate appearing near the top of multiple rankings accumulates evidence from each ranking.

### Example

Consider three candidate source files.

| Candidate | BM25 rank | Vector rank |
|---|---:|---:|
| `shipping.py` | 1 | 2 |
| `checkout.py` | 3 | 1 |
| `utils.py` | 2 | 8 |

Rank fusion rewards candidates that consistently appear near the top of the retrieval results.

The hybrid retriever also supports multiple queries and deduplicates candidates using their chunk identifiers.

**Implementation:** [hybrid.py](../src/repopilot/retrieval/hybrid.py)

## 6. Symbol graph

Lexical and vector search can miss relevant code when a defect involves multiple functions or modules.

RepoPilot builds a symbol graph from parsed repository information to capture relationships between source components.

```mermaid
flowchart TD
    A[checkout.py] --> B[order_total]
    B --> C[shipping_fee]
    C --> D[shipping.py]
    E[test_checkout.py] --> B
```

The graph helps identify code connected through imports, function calls and other statically discoverable relationships.

For example, an issue may describe an incorrect checkout total while the underlying defect exists inside a shipping calculation.

Graph traversal helps connect these locations.

**Implementation:** [symbol_graph.py](../src/repopilot/indexing/symbol_graph.py)

## 7. Graph expansion

Initial retrieval results act as starting points for exploring related source code.

The expansion process follows graph relationships within a configurable hop limit.

```mermaid
flowchart LR
    A[Initial Match] --> B[Direct Dependency]
    B --> C[Indirect Dependency]
```

| Distance | Interpretation |
|---|---|
| 0 hops | Initially retrieved source |
| 1 hop | Directly connected source |
| 2 hops | Source connected through an intermediate symbol |

The hop limit controls how far retrieval can expand beyond its initial matches.

A larger search radius can discover additional dependencies but may introduce irrelevant context.

**Implementation:** [graph_expand.py](../src/repopilot/retrieval/graph_expand.py)

## 8. Reranking

After candidate retrieval and graph expansion, RepoPilot evaluates candidates using additional code-specific relevance signals.

These include:

| Signal | Purpose |
|---|---|
| Initial retrieval score | Preserve search relevance |
| Symbol-name matching | Prioritize functions or classes mentioned in the issue |
| File-path matching | Identify relevant modules and directories |
| Content overlap | Measure shared query and source terms |
| Graph distance | Prioritize closely connected dependencies |

Reranking helps select useful evidence when many source chunks contain similar terminology.

The final evidence is provided to downstream agents with its associated source citations.

**Implementation:** [reranker.py](../src/repopilot/retrieval/reranker.py)

## 9. Test impact analysis

RepoPilot maintains relationships between source symbols and potentially affected tests.

The coverage map supports:

- Static analysis of test references
- Existing dynamic coverage data when explicitly supplied

The standard runtime builds the coverage map using static analysis.

For example:

| Source symbol | Potentially affected test |
|---|---|
| `shipping_fee` | `test_shipping_threshold` |
| `order_total` | `test_checkout_total` |
| `apply_discount` | `test_discount_calculation` |

These relationships help the Navigator construct an impact set.

The Tester can execute affected tests before running the complete test suite.

Static analysis provides an estimate of test impact. Dynamic dispatch, indirect calls and incomplete test references may reduce its accuracy.

**Implementation:**

- [coverage_map.py](../src/repopilot/indexing/coverage_map.py)
- [impact.py](../src/repopilot/retrieval/impact.py)

## 10. Retrieval configuration

Retrieval settings are maintained in [configs/retrieval.yaml](../configs/retrieval.yaml).

The current configuration includes:

```yaml
retrieval:
  initial_top_k: 30
  final_top_k: 10
  fusion_k: 60
  weights:
    bm25: 0.45
    vector: 0.40
    graph: 0.15

graph:
  max_hops: 2
  include_imports: true

reranker:
  exact_symbol_boost: 0.35
  path_match_boost: 0.20
  call_distance_decay: 0.15
  min_score_threshold: 0.05
```

The standard runtime uses the lexical and vector weights during rank fusion. Graph expansion and navigation are performed separately.

Some configuration fields are specific to individual components or evaluation paths. The effective runtime behavior is determined by the component initialization in `runtime.py`.

## 11. Retrieval evaluation

RepoPilot evaluates retrieval independently from complete software repair.

The evaluation compares configurations such as:

- BM25 only
- Vector only
- Hybrid retrieval with reranking
- Full navigation pipeline

Retrieval performance is measured using metrics including Recall@5 and Recall@10.

These metrics help determine whether relevant source code appears among the highest-ranked candidates.

Successful retrieval is one part of the repair process. Generating a correct patch also depends on issue interpretation, evidence quality and verification.

Detailed results are available in [Evaluation and Results](evaluation.md).

## Limitations

- Feature hashing has limited semantic understanding.
- Static dependency analysis may miss runtime relationships.
- Large repositories can produce noisy retrieval candidates.
- Retrieved context may exclude information required for a complete repair.
- Ranking quality depends on the issue description and available source evidence.

## Related documentation

- [System Architecture](architecture.md)
- [Agent System](agents.md)
- [Evaluation and Results](evaluation.md) 