from pathlib import Path
import re

POLICIES_DIR = Path("backend/policies")
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "can", "will", "what", "how", "does", "policy", "rule", "rules", "about",
    "have", "has", "not", "but", "you", "your", "our", "all", "any", "get",
}


def load_policy_chunks() -> list[dict]:
    """Read all markdown files in backend/policies/ and split by ### section."""
    chunks: list[dict] = []
    for path in sorted(POLICIES_DIR.glob("*.md")):
        doc_name = path.stem
        text = path.read_text(encoding="utf-8")
        current_section = "Overview"
        buffer: list[str] = []

        for line in text.splitlines():
            heading = re.match(r"^###\s+([\d.]+)?\s*(.*)$", line.strip())
            if heading:
                if buffer:
                    content = " ".join(buffer).strip()
                    if content:
                        chunks.append({
                            "doc_name": doc_name,
                            "section": current_section,
                            "content": content,
                        })
                sec_num = heading.group(1) or ""
                sec_title = heading.group(2) or ""
                current_section = sec_num if sec_num else sec_title
                buffer = [sec_title] if sec_num and sec_title else []
            elif line.strip().startswith("##"):
                continue
            elif line.strip():
                buffer.append(line.strip())

        if buffer:
            content = " ".join(buffer).strip()
            if content:
                chunks.append({
                    "doc_name": doc_name,
                    "section": current_section,
                    "content": content,
                })

    return chunks


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w for w in words if len(w) > 2 and w not in STOPWORDS}


def search_policies(query: str, top_k: int = 3) -> list[dict]:
    """Simple keyword overlap search over policy documents."""
    query_tokens = _tokenize(query)
    if not query_tokens:
        return []

    scored: list[tuple[int, dict]] = []
    min_score = 2 if len(query_tokens) >= 2 else 1
    for chunk in load_policy_chunks():
        haystack = f"{chunk['doc_name']} {chunk['section']} {chunk['content']}"
        chunk_tokens = _tokenize(haystack)
        score = len(query_tokens & chunk_tokens)
        if score >= min_score:
            scored.append((score, {**chunk, "score": score}))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in scored[:top_k]]
