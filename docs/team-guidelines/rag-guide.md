# RAG Pipeline Developer Onboarding & Contribution Guide

> **Module Role**: Retrieval-Augmented Generation & Vector Storage (ChromaDB, Local ONNX Embeddings, Semantic Search, Policy Ingestion)
> **Repository**: `infosys-agentic-ai-event-management-team-b`
> **Target Directory**: `backend/rag/` and `backend/documents/`
> **Status**: **Fully Implemented Baseline** (ChromaDB persistent collection, local ONNX embeddings, 5 embedded policy documents, and `@tool` retrieval are operational; file ingestion loaders and chunking pipeline ongoing)

---

## A. Module Overview

The Retrieval-Augmented Generation (RAG) module provides grounded contextual retrieval for event policies, venue guidelines, pricing schedules, cancellation rules, and facility safety FAQs. It utilizes **ChromaDB** as the embedded vector database running locally with **ONNX MiniLM-L6-v2** embeddings (`DefaultEmbeddingFunction`), requiring zero external API keys or cloud embedding services.

### Core Capabilities
1. **Zero-Cloud Embeddings**: Uses ChromaDB's built-in ONNX runtime to generate 384-dimensional dense vectors fully locally and deterministically.
2. **Persistent Storage**: Retains indexed vectors and metadata inside `data/chroma_db/` using cosine distance space (`hnsw:space: cosine`).
3. **5 Pre-Seeded Policy Documents**:
   - `policy-venue-booking`: Booking horizon, pricing per hall, setup windows, fire-code limits.
   - `policy-event-cancellation`: Organizer cancellation penalty tiers (14 days, 3-14 days, <72 hours) and automatic attendee refunding.
   - `policy-participant-registration`: Ticket types, duplicate restrictions, refund percentage schedule.
   - `policy-catering-av`: 72-hour catering headcount deadline, AV capabilities, Rooftop Pavilion 22:00 curfew.
   - `policy-accessibility-safety`: ADA compliance, elevator access across Buildings A/B/C, check-in procedure, Code of Conduct.
4. **Agent Tool Integration**: Exposes `search_event_knowledge` as an annotated LangChain `@tool` callable by the LangGraph agent during conversational reasoning.

> [!NOTE]
> The current baseline seeds knowledge documents from an in-memory dictionary. A full file-based document loader pipeline for Markdown, PDF, and DOCX files in `backend/documents/` is planned. The system is **not production-ready**.

---

## B. Folder Ownership & Monorepo Boundaries

As the RAG developer, your primary domain covers `backend/rag/` and the knowledge documents directory `backend/documents/`.

```text
backend/
â”œâ”€â”€ rag/                                   # [PRIMARY OWNERSHIP]
â”‚   â”œâ”€â”€ __init__.py
â”‚   â””â”€â”€ knowledge.py                       # Vector store connection, embeddings, seeding, search tool
â”œâ”€â”€ documents/                             # [PRIMARY OWNERSHIP - FUTURE]
â”‚   â”œâ”€â”€ venue_booking_policy.md
â”‚   â”œâ”€â”€ cancellation_and_refunds.md
â”‚   â”œâ”€â”€ catering_and_av_guidelines.md
â”‚   â””â”€â”€ accessibility_and_safety_faq.md
â”œâ”€â”€ agent/                                 # [CONSUMES RAG TOOL]
â”‚   â””â”€â”€ nodes.py                           # Imports search_event_knowledge
â”œâ”€â”€ api/                                   # [STARTUP LIFESPAN]
â”‚   â””â”€â”€ chat.py                            # Calls initialize_knowledge_base() during app startup
â”œâ”€â”€ data/                                  # [GENERATED RUNTIME DATA]
â”‚   â””â”€â”€ chroma_db/                         # ChromaDB SQLite + Parquet/HNSW index files
â””â”€â”€ tests/
    â””â”€â”€ test_tools.py                      # Contains test_rag_knowledge_base_roundtrip
```

---

## C. Prerequisites

Before developing RAG pipeline enhancements, ensure familiarity with:
1. **Vector Database Concepts**: Dense vector embeddings, HNSW (Hierarchical Navigable Small World) indexing, distance metrics (Cosine distance, Euclidean, Dot Product).
2. **ChromaDB API**: Persistent client initialization (`chromadb.PersistentClient`), collection management (`get_or_create_collection`), upsert operations, and query filtering.
3. **Embedding Models**: Sentence-Transformers architecture (`all-MiniLM-L6-v2`), token limits, ONNX model caching.
4. **Retrieval Tuning**: Top-K retrieval, distance thresholding, semantic chunking strategies, and metadata tagging.

---

## D. Initial Setup

### 1. Virtual Environment & Dependencies
```powershell
cd d:\Projects\infosys-agentic-ai-event-management-team-b\backend
.venv\Scripts\Activate.ps1
```
Verify `chromadb>=1.0.0` is installed.

### 2. Configure ChromaDB Storage Directory
In `backend/.env`, verify the persistence location:
```ini
CHROMA_PERSIST_DIR=data/chroma_db
```
Optional: You can specify a local cache directory for the ONNX model files:
```ini
CHROMA_MODEL_CACHE=data/model_cache
```

### 3. Verify Local Knowledge Base Seeding
Run python in interactive mode to test collection creation and seeding:
```python
from rag.knowledge import initialize_knowledge_base, query_knowledge_base

count = initialize_knowledge_base()
print(f"Collection initialized with {count} documents.")

results = query_knowledge_base("What is the refund policy for cancellations?", top_k=2)
for r in results:
    print(r["source"], "-> Distance:", r["distance"])
    print(r["content"][:100], "...\n")
```

---

## E. Development Workflow

### 1. Adding New Knowledge Documents Programmatically
Use `add_documents()` to insert or update documents without wiping the database:
```python
from rag.knowledge import add_documents

new_policies = [
    {
        "id": "policy-parking-transport",
        "source": "parking_and_transport_faq.md",
        "category": "logistics",
        "text": (
            "Parking & Transportation: Free underground parking is available for all attendees "
            "in Building A and B lots. Electric vehicle (EV) charging stations are located on Level P1. "
            "Shuttle buses run every 15 minutes between the local metro station and Main Gate."
        ),
    }
]

add_documents(new_policies)
```

### 2. Implementing File-Based Document Ingestion (`backend/documents/`)
To support external documentation files:
1. Create `backend/documents/` for raw `.md` or `.txt` policy files.
2. Build an ingestion loader in `backend/rag/loader.py`:
   - Read text files.
   - Chunk text using sliding windows or header-based markdown chunking (e.g. 500 characters with 100 character overlap).
   - Generate unique deterministic document IDs (e.g., `hashlib.sha256(content.encode()).hexdigest()[:16]`).
   - Call `add_documents()`.

### 3. Tuning Retrieval Parameters & Filtering
In `query_knowledge_base(query, top_k, ...)`:
- **Cosine Distance Filtering**: Filter out low-confidence results where `distance > 0.65` (in cosine distance, lower indicates greater similarity).
- **Metadata Filtering**: Pass `where` clauses to ChromaDB to restrict results by category:
  ```python
  collection.query(
      query_texts=[query],
      n_results=top_k,
      where={"category": "venue_policy"}
  )
  ```

---

## F. Architecture & Integration Guidelines

### 1. Integration with the LangGraph Agent
The RAG search is exposed as a LangChain tool in `backend/rag/knowledge.py`:
```python
class KnowledgeQueryInput(BaseModel):
    query: str = Field(..., min_length=2, description="Natural-language policy or FAQ question.")
    top_k: int = Field(default=4, ge=1, le=10, description="Number of matching passages to return.")

@tool(args_schema=KnowledgeQueryInput)
def search_event_knowledge(query: str, top_k: int = 4) -> dict[str, Any]:
    """Search event management policies, venue guidelines, refund rules, and FAQs via RAG."""
    matches = query_knowledge_base(query=query, top_k=top_k)
    sources = sorted({str(m["source"]) for m in matches})
    return {
        "success": True,
        "data": {"matches": matches, "sources": sources}
    }
```
When a user asks: *"Can I get a refund if I cancel 5 days before the event?"*, the agent selects `search_event_knowledge`, inspects the refund schedule from `registration_refund_policy.md`, and cites the source document in `AgentResponse.sources`.

### 2. Startup Seeding via FastAPI Lifespan
In `backend/api/chat.py`, `lifespan` automatically executes `initialize_knowledge_base()` on application start. If `data/chroma_db/` already contains vectors, it logs the existing document count and avoids redundant disk writes.

---

## G. Testing

### 1. Running Deterministic Offline Tests
Because downloading the ONNX model can introduce network flakiness in automated testing environments, `tests/test_tools.py` provides a `DeterministicEmbeddingFunction` that hashes text into 16-dimensional vectors:
```powershell
pytest -v tests/test_tools.py -k test_rag_knowledge_base_roundtrip
```

### 2. Writing Semantic Retrieval Quality Tests
Create an integration test to evaluate retrieval accuracy on realistic queries:
```python
def test_policy_retrieval_accuracy():
    results = query_knowledge_base("What time must loud music stop at the Rooftop?")
    assert len(results) > 0
    top_result = results[0]
    assert "curfew" in top_result["content"].lower() or "22:00" in top_result["content"]
    assert top_result["source"] == "catering_and_av_guidelines.md"
```

---

## H. Git Contribution Workflow

### 1. Branch Naming Convention
- `feature/rag-markdown-loader`
- `feature/rag-distance-thresholding`
- `feature/rag-policy-documents`
- `feature/rag-chunking-pipeline`

### 2. Commit Message Standards
- `feat(rag): add markdown file loader for backend/documents/`
- `feat(rag): ingest parking and equipment rental guidelines`
- `fix(rag): filter out documents with cosine distance exceeding 0.70`
- `test(rag): add precision benchmark tests for policy retrieval`

### 3. Pull Request Requirements
- List added or modified policy documents.
- Provide sample queries and their retrieved chunks + distance scores.
- Confirm zero external API requirements (must work fully offline).

---

## I. RAG Completion Checklist

- [ ] Verify local ChromaDB storage initializes in `data/chroma_db/`.
- [ ] Confirm ONNX MiniLM embeddings generate without external network calls.
- [ ] Implement file-based document loader reading from `backend/documents/*.md`.
- [ ] Implement text chunking with metadata extraction (source file, category).
- [ ] Add distance score filtering to eliminate irrelevant retrieval hits.
- [ ] Support category filtering in `search_event_knowledge` tool parameters.
- [ ] Verify `pytest -v tests/test_tools.py -k test_rag` passes cleanly.
