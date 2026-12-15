import heapq

class TrieNode:
    def __init__(self):
        self.children = {}
        self.is_end = False
        self.doc_freq = 0
        self.display_form = None


class Trie:
    def __init__(self):
        self.root = TrieNode()

    def insert(self, term: str, df: int, display_form: str = None):
        node = self.root
        for ch in term:
            node = node.children.setdefault(ch, TrieNode())
        node.is_end = True
        node.doc_freq = df
        node.display_form = display_form or term  # falls back to stem if none given

    def completions(self, prefix: str, limit: int = 10) -> list[str]:
        if limit <= 0:
            return []

        node = self.root

        # Find the Trie node corresponding to the prefix.
        for ch in prefix:
            if ch not in node.children:
                return []
            node = node.children[ch]

        # Maintain only the best K candidates.
        # Each entry is (document_frequency, display_form).
        top_results = []

        def dfs(current):
            if current.is_end:
                candidate = (
                    current.doc_freq,
                    current.display_form
                )

                if len(top_results) < limit:
                    heapq.heappush(top_results, candidate)

                elif candidate > top_results[0]:
                    heapq.heapreplace(top_results, candidate)

            # Visit every matching candidate.
            for child in current.children.values():
                dfs(child)

        dfs(node)

        # Highest frequency first.
        top_results.sort(reverse=True)

        return [word for _, word in top_results]