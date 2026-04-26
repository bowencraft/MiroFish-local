"""Sentence splitting tuned for Chinese narrative text."""

from __future__ import annotations

import re


class ChineseSentenceSplitter:
    """Split Chinese text into short evidence-ready sentences."""

    _sentence_break = re.compile(r"(?<=[。！？!?；;])\s*")
    _whitespace = re.compile(r"[ \t\r\f\v]+")
    _table_separator = re.compile(r"\|\|+")
    _single_cell = re.compile(r"\|")
    _heading_line = re.compile(
        r"^(?:={3,}.*={3,}|第[一二三四五六七八九十百\d]+章[:：].*|[0-9]+(?:\.[0-9]+)*[.、：:].*|[-=]{3,}|《.*》.*pdf.*)$",
        re.IGNORECASE,
    )
    _mostly_ascii = re.compile(r"^[A-Za-z0-9 _./:-]+$")
    _metadata_line = re.compile(r"^(?:维度|内容细节|时间/地点|涉及人物|核心事件|动作分析|分析|原文引述|结论)[:： ]?")
    _joinable_end = re.compile(r"[，、：:（(《“\"'…]|[A-Za-z]$")

    def split(self, text: str) -> list[str]:
        normalized = self._normalize(text)
        if not normalized:
            return []

        sentences: list[str] = []
        for block in self._prepare_blocks(normalized):
            block = block.strip(" 。；;")
            if not block:
                continue
            sentences.extend(self._split_block(block))

        return sentences

    def _normalize(self, text: str) -> str:
        return self._whitespace.sub(" ", (text or "")).strip()

    def _prepare_blocks(self, text: str) -> list[str]:
        prepared: list[str] = []
        current = ""

        for raw_line in text.splitlines():
            line = self._sanitize_line(raw_line)
            if not line:
                if current:
                    prepared.append(current)
                    current = ""
                continue

            if not current:
                current = line
                continue

            if self._should_join(current, line):
                current += line
            else:
                prepared.append(current)
                current = line

        if current:
            prepared.append(current)

        return prepared

    def _sanitize_line(self, raw_line: str) -> str:
        line = self._normalize(raw_line)
        if not line:
            return ""
        if self._heading_line.match(line):
            return ""
        if self._mostly_ascii.match(line):
            return ""

        line = self._table_separator.sub("。", line)
        line = self._single_cell.sub(" ", line)
        line = re.sub(r"\s+", " ", line).strip()

        if not line:
            return ""
        if set(line) <= {"-", "—", "_", ".", "。"}:
            return ""
        return line

    def _should_join(self, current: str, next_line: str) -> bool:
        if self._metadata_line.match(next_line):
            return True
        if current.endswith(("。", "！", "？", "；", ";")):
            return False
        if self._joinable_end.search(current):
            return True
        return len(current) < 36

    def _split_block(self, block: str) -> list[str]:
        parts = self._sentence_break.split(block)
        sentences = [part.strip() for part in parts if part.strip()]
        if sentences:
            return sentences
        return [block.strip()] if block.strip() else []
