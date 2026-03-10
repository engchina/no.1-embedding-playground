"""Tests for document service."""

from playground.app.services.document_service import (
    chunk_by_characters,
    chunk_by_paragraphs,
    chunk_by_sentences,
    decompose_query,
)


def test_chunk_by_sentences():
    text = "これは文1です。これは文2です。これは文3です。"
    chunks = chunk_by_sentences(text, max_chunk_size=20, overlap=5)
    assert len(chunks) >= 2
    assert all(len(c) > 0 for c in chunks)


def test_chunk_by_characters():
    text = "あ" * 100
    chunks = chunk_by_characters(text, chunk_size=30, overlap=5)
    assert len(chunks) >= 3


def test_chunk_by_paragraphs():
    text = "段落1\n\n段落2\n\n段落3"
    chunks = chunk_by_paragraphs(text)
    assert len(chunks) == 3


def test_decompose_query():
    result = decompose_query("世帯管理番号")
    assert result["full"] == "世帯管理番号"
    assert len(result["characters"]) == 6
    assert len(result["morphemes"]) >= 2
    assert len(result["bigrams"]) == 5


def test_decompose_query_mixed():
    result = decompose_query("ABC 世帯")
    assert "ABC" in result["morphemes"]
    assert result["full"] == "ABC 世帯"
