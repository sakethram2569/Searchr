from trie import Trie
from spellcheck import spellcheck, spellcheck_with_distance


def build_trie(entries):
    trie = Trie()

    for term, frequency in entries:
        trie.insert(term, frequency)

    return trie


def test_spellcheck_handles_character_substitution():
    trie = build_trie([("cat", 10)])

    assert spellcheck("cot", trie) == "cat"


def test_spellcheck_handles_character_insertion():
    trie = build_trie([("cat", 10)])

    assert spellcheck("ct", trie) == "cat"


def test_spellcheck_handles_character_deletion():
    trie = build_trie([("cat", 10)])

    assert spellcheck("caat", trie) == "cat"


def test_spellcheck_prefers_higher_document_frequency():
    trie = build_trie([
        ("cat", 5),
        ("dot", 20),
    ])

    assert spellcheck("cot", trie) == "dot"


def test_spellcheck_respects_maximum_edit_distance():
    trie = build_trie([("cat", 10)])

    assert spellcheck("cot", trie, max_edits=0) is None
    assert spellcheck("dog", trie, max_edits=2) is None


def test_spellcheck_returns_none_without_valid_candidate():
    trie = build_trie([
        ("search", 10),
        ("engine", 5),
    ])

    assert spellcheck("xyz", trie) is None

def test_spellcheck_prefers_closer_word_over_more_common_word():
    trie = Trie()
    trie.insert("cat", 1)      # 1 edit from "cot"
    trie.insert("cats", 100)   # 2 edits from "cot", but far more common

    assert spellcheck("cot", trie) == "cat"


def test_spellcheck_with_distance_reports_edit_count():
    trie = Trie()
    trie.insert("coffee", 5)

    assert spellcheck_with_distance("cofee", trie) == ("coffee", 1)
    assert spellcheck_with_distance("xyz", trie) is None
