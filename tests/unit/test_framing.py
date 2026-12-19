# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from archon_copilot.framing import (
    MAX_MESSAGE_BYTES,
    Eof,
    LineReader,
    Message,
    Oversized,
)


def test_line_of_exactly_the_limit_is_accepted() -> None:
    reader = LineReader()

    frames = reader.feed(b"a" * MAX_MESSAGE_BYTES + b"\n")

    assert frames == [Message(b"a" * MAX_MESSAGE_BYTES)]


def test_line_over_the_limit_is_oversized_and_reading_continues() -> None:
    reader = LineReader()
    payload = b"a" * (MAX_MESSAGE_BYTES + 1) + b"\n" + b'{"ok":1}\n'

    frames = []
    for start in range(0, len(payload), 1_000_003):
        frames.extend(reader.feed(payload[start : start + 1_000_003]))

    assert frames == [Oversized(), Message(b'{"ok":1}')]


def test_multibyte_utf8_split_across_chunks_decodes() -> None:
    line = '{"text":"ä€😀"}'.encode()
    reader = LineReader()

    frames = []
    for byte in line + b"\n":
        frames.extend(reader.feed(bytes([byte])))

    assert len(frames) == 1
    assert isinstance(frames[0], Message)
    assert frames[0].data.decode("utf-8") == '{"text":"ä€😀"}'


def test_blank_lines_are_skipped() -> None:
    reader = LineReader()

    assert reader.feed(b"\n\r\n   \n{}\n\n") == [Message(b"{}")]


def test_finish_yields_eof() -> None:
    assert LineReader().finish() == [Eof()]


def test_final_line_without_newline_is_handled_before_eof() -> None:
    reader = LineReader()

    assert reader.feed(b'{"a":1}') == []
    assert reader.finish() == [Message(b'{"a":1}'), Eof()]
