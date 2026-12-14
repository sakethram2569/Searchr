from tokenizer import tokenize, tokenize_with_surface


def test_tokenize_lowercases_removes_stopwords_and_stems():
    result = tokenize("The algorithms run quickly")

    assert result == ["algorithm", "run", "quickli"]


def test_tokenize_handles_punctuation_and_numbers():
    result = tokenize("Searchr, 2026: search engine!")

    assert result == ["searchr", "search", "engin"]


def test_tokenize_empty_input():
    result = tokenize("")

    assert result == []


def test_tokenize_with_surface_preserves_original_words():
    result = tokenize_with_surface("The algorithms run quickly")

    assert result == [
        ("algorithms", "algorithm"),
        ("run", "run"),
        ("quickly", "quickli")
    ]