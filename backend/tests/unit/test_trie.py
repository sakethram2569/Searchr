from trie import Trie


def build_trie(entries):
    trie = Trie()

    for term, frequency, display_form in entries:
        trie.insert(term, frequency, display_form)

    return trie


def test_completions_return_matching_prefixes_by_frequency():
    trie = build_trie([
        ("search", 5, "Search"),
        ("security", 20, "Security"),
        ("season", 10, "Season"),
    ])

    assert trie.completions("se", limit=3) == [
        "Security",
        "Season",
        "Search",
    ]


def test_completions_return_empty_for_unknown_prefix():
    trie = build_trie([
        ("search", 10, "Search"),
    ])

    assert trie.completions("xyz") == []


def test_completions_respect_limit():
    trie = build_trie([
        ("apple", 30, "Apple"),
        ("apply", 40, "Apply"),
        ("application", 20, "Application"),
        ("appreciate", 10, "Appreciate"),
    ])

    assert trie.completions("app", limit=2) == [
        "Apply",
        "Apple",
    ]


def test_completions_support_empty_prefix():
    trie = build_trie([
        ("apple", 10, "Apple"),
        ("banana", 30, "Banana"),
        ("cherry", 20, "Cherry"),
    ])

    assert trie.completions("", limit=2) == [
        "Banana",
        "Cherry",
    ]


def test_completions_do_not_skip_high_frequency_candidates():
    trie = build_trie([
        ("prea", 1, "Prea"),
        ("preb", 2, "Preb"),
        ("prec", 3, "Prec"),
        ("pred", 100, "Pred"),
    ])

    assert trie.completions("pre", limit=1) == ["Pred"]

def test_completions_return_empty_for_zero_limit():
    trie = build_trie([
        ("search", 10, "Search"),
    ])

    assert trie.completions("se", limit=0) == []


def test_completions_return_empty_for_negative_limit():
    trie = build_trie([
        ("search", 10, "Search"),
    ])

    assert trie.completions("se", limit=-1) == []

def test_non_terminal_prefix_is_not_returned_as_completion():
    trie = build_trie([
        ("search", 10, "Search"),
    ])

    assert trie.completions("se", limit=5) == ["Search"]

def test_completions_default_limit_is_ten():
    trie = build_trie([
        (f"pre{chr(97 + i)}", i + 1, f"Pre{chr(97 + i)}")
        for i in range(12)
    ])

    result = trie.completions("pre")

    assert len(result) == 10

    assert result == [
        "Prel",
        "Prek",
        "Prej",
        "Prei",
        "Preh",
        "Preg",
        "Pref",
        "Pree",
        "Pred",
        "Prec",
    ]