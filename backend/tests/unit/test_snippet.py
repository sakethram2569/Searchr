from snippet import (
    build_char_offsets,
    generate_snippet,
    highlight_full_content,
)


def test_build_char_offsets_excludes_stopwords():
    content = "The quick brown fox"

    assert build_char_offsets(content) == [
        (4, 9),
        (10, 15),
        (16, 19),
    ]


def test_generate_snippet_highlights_correct_token_position():
    content = "The quick brown fox jumps."

    result = generate_snippet(
        content,
        {"brown": [1]},
        window_chars=100,
    )

    assert result == "The quick <mark>brown</mark> fox jumps."


def test_generate_snippet_handles_empty_matches():
    result = generate_snippet(
        "abcdefghij",
        {},
        window_chars=5,
    )

    assert result == "abcde..."


def test_generate_snippet_returns_short_content_unchanged():
    content = "Nothing to highlight."

    result = generate_snippet(
        content,
        {},
        window_chars=100,
    )

    assert result == content


def test_highlight_full_content_marks_multiple_terms():
    content = "The quick brown fox jumps."

    result = highlight_full_content(
        content,
        {
            "quick": [0],
            "brown": [1],
        },
    )

    assert result == (
        "The <mark>quick</mark> "
        "<mark>brown</mark> fox jumps."
    )


def test_highlight_full_content_returns_unchanged_text_without_matches():
    content = "Nothing to highlight."

    assert highlight_full_content(content, {}) == content