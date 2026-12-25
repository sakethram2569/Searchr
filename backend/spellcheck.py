from collections import deque


def spellcheck_with_distance(query_term: str, trie, max_edits: int = 2) -> tuple[str, int] | None:
    """
    BFS over states (trie_node, remaining_query_suffix, path_so_far, edits_used).
    At each step, try:
      - match next char (0 edits, advance both)
      - delete a query char (1 edit, advance query only, trie stays)
      - insert a trie char (1 edit, advance trie only, query stays)
      - substitute (1 edit, advance both, trie char != query char)
    Among all trie words reached within max_edits, return the CLOSEST one
    (fewest edits); only among equally close words does the most common
    one (highest doc_freq) win.
    """
    start = (trie.root, query_term, "", 0)
    visited = set()
    queue = deque([start])
    best = None  # (edits, -doc_freq, word): smaller is better

    while queue:
        node, remaining, path, edits = queue.popleft()

        state_key = (id(node), remaining, edits)
        if state_key in visited:
            continue
        visited.add(state_key)

        if edits > max_edits:
            continue

        if node.is_end and remaining == "":
            candidate = (edits, -node.doc_freq, path)
            if best is None or candidate < best:
                best = candidate

        if edits == max_edits and remaining == "":
            continue

        if remaining:
            ch = remaining[0]
            if ch in node.children:
                queue.append((node.children[ch], remaining[1:], path + ch, edits))

        if edits < max_edits:
            if remaining:
                queue.append((node, remaining[1:], path, edits + 1))
            for ch, child in node.children.items():
                queue.append((child, remaining, path + ch, edits + 1))
            if remaining:
                for ch, child in node.children.items():
                    if ch != remaining[0]:
                        queue.append((child, remaining[1:], path + ch, edits + 1))

    if best is None:
        return None
    edits, _, word = best
    return word, edits


def spellcheck(query_term: str, trie, max_edits: int = 2) -> str | None:
    """Same search, but returns only the corrected word (or None)."""
    hit = spellcheck_with_distance(query_term, trie, max_edits)
    return hit[0] if hit else None