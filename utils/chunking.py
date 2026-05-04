"""
Content chunking module — splits long text into manageable chunks
by paragraph boundaries, with optional sentence-level fallback.
"""

import re

class ContentChunker:
    def __init__(self, max_chunk_size=1000, min_chunk_size=50):
        self.max_chunk_size = max_chunk_size
        self.min_chunk_size = min_chunk_size

    def chunk_text(self, text):
        if not text or not text.strip():
            return []

        paragraphs = self._split_paragraphs(text)
        chunks = []
        current_chunk = ""

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            if len(para) > self.max_chunk_size:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                    current_chunk = ""

                sub_chunks = self._split_sentences(para)
                for sc in sub_chunks:
                    sc = sc.strip()
                    if not sc:
                        continue
                    if len(current_chunk) + len(sc) <= self.max_chunk_size:
                        current_chunk = (current_chunk + " " + sc).strip()
                    else:
                        if current_chunk:
                            chunks.append(current_chunk.strip())
                        current_chunk = sc
            else:
                if len(current_chunk) + len(para) <= self.max_chunk_size:
                    current_chunk = (current_chunk + "\n" + para).strip()
                else:
                    chunks.append(current_chunk.strip())
                    current_chunk = para

        if current_chunk and len(current_chunk.strip()) >= self.min_chunk_size:
            chunks.append(current_chunk.strip())

        if not chunks:
            chunks = [text.strip()]

        return chunks

    def _split_paragraphs(self, text):
        blocks = re.split(r'\n\s*\n|\r\n\s*\r\n', text)
        return [b for b in blocks if b.strip()]

    def _split_sentences(self, text):
        sentences = re.split(r'(?<=[.!?])\s+', text)
        result = []
        for s in sentences:
            s = s.strip()
            if s:
                result.append(s)
        if not result:
            result = [text]
        return result
