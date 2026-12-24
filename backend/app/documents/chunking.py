"""Split page text into overlapping pieces small enough for the embedding model."""
WORDS = 220
OVERLAP = 40
MAX_CHARS = 1600


def split(pages: list[str]) -> list[tuple[int, str]]:
    """Return (page number, text). A piece never crosses a page, so citations stay exact."""
    chunks = []
    for number, page in enumerate(pages, 1):
        words = []
        for word in page.split():  # very long "words" are cut so nothing is lost later
            words += [word[i:i + MAX_CHARS] for i in range(0, len(word), MAX_CHARS)]
        start = 0
        while start < len(words):
            end, size = start, 0
            while end < len(words) and end - start < WORDS and size + len(words[end]) < MAX_CHARS + 1:
                size += len(words[end]) + 1
                end += 1
            end = max(end, start + 1)
            chunks.append((number, " ".join(words[start:end])))
            if end == len(words):
                break
            start = max(end - OVERLAP, start + 1)
    return chunks
