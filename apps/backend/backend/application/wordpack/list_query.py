from __future__ import annotations

from dataclasses import dataclass
from heapq import nlargest
from operator import itemgetter
from typing import Literal

from ...domain.wordpack.repositories import WordPackListFlagsTuple

WordPackSearchMode = Literal["prefix", "suffix", "contains"]
WordPackVisibilityFilter = Literal["all", "public", "private"]
WordPackGenerationFilter = Literal["all", "generated", "not_generated"]
WordPackSortKey = Literal["created_at", "updated_at", "lemma", "total_examples"]
WordPackSortOrder = Literal["asc", "desc"]


@dataclass(frozen=True)
class WordPackFacetCounts:
    """Counts for each alternate facet value across the current server-side scope."""

    public: int
    private: int
    generated: int
    not_generated: int


@dataclass(frozen=True)
class WordPackListQueryResult:
    rows: list[WordPackListFlagsTuple]
    recent_rows: list[WordPackListFlagsTuple]
    total: int
    filtered_total: int
    facet_counts: WordPackFacetCounts


def _total_examples(row: WordPackListFlagsTuple) -> int:
    return sum(max(0, int(value)) for value in row[6].values())


def _matches_search(
    row: WordPackListFlagsTuple,
    *,
    search: str,
    search_mode: WordPackSearchMode,
) -> bool:
    if not search:
        return True
    lemma = row[1].casefold()
    if search_mode == "prefix":
        return lemma.startswith(search)
    if search_mode == "suffix":
        return lemma.endswith(search)
    return search in lemma


def _sort_rows(
    rows: list[WordPackListFlagsTuple],
    *,
    sort_key: WordPackSortKey,
    sort_order: WordPackSortOrder,
) -> list[WordPackListFlagsTuple]:
    if sort_key == "lemma":
        key = lambda row: row[1].casefold()
    elif sort_key == "total_examples":
        key = _total_examples
    elif sort_key == "created_at":
        key = lambda row: row[3]
    else:
        key = lambda row: row[4]
    return sorted(rows, key=key, reverse=sort_order == "desc")


def query_word_pack_rows(
    rows: list[WordPackListFlagsTuple],
    *,
    limit: int,
    offset: int,
    search: str = "",
    search_mode: WordPackSearchMode = "contains",
    visibility: WordPackVisibilityFilter = "all",
    generation: WordPackGenerationFilter = "all",
    sort_key: WordPackSortKey = "created_at",
    sort_order: WordPackSortOrder = "desc",
) -> WordPackListQueryResult:
    """Apply all list conditions before slicing the requested page."""

    # 同順位の ID 順はページと最近の 3 件で共有し、検索で除外した行も最近の候補に残す。
    stable_rows = sorted(rows, key=lambda row: (row[0].casefold(), row[0]))
    recent_rows = nlargest(3, stable_rows, key=itemgetter(4))
    normalized_search = search.strip().casefold()
    filtered_rows: list[WordPackListFlagsTuple] = []
    public = private = generated = not_generated = 0
    for row in stable_rows:
        if not _matches_search(row, search=normalized_search, search_mode=search_mode):
            continue
        is_public = row[9]
        is_generated = any(count > 0 for count in row[6].values())
        matches_visibility = visibility == "all" or is_public == (visibility == "public")
        matches_generation = generation == "all" or is_generated == (generation == "generated")

        # 各候補件数には、自分以外の絞り込み条件だけを適用する。
        if matches_generation:
            if is_public:
                public += 1
            else:
                private += 1
        if matches_visibility:
            if is_generated:
                generated += 1
            else:
                not_generated += 1
        if matches_visibility and matches_generation:
            filtered_rows.append(row)

    ordered_rows = _sort_rows(
        filtered_rows,
        sort_key=sort_key,
        sort_order=sort_order,
    )
    normalized_offset = max(0, int(offset))
    normalized_limit = max(0, int(limit))
    page_rows = ordered_rows[
        normalized_offset : normalized_offset + normalized_limit
    ]

    return WordPackListQueryResult(
        rows=page_rows,
        recent_rows=recent_rows,
        total=len(rows),
        filtered_total=len(filtered_rows),
        facet_counts=WordPackFacetCounts(
            public=public,
            private=private,
            generated=generated,
            not_generated=not_generated,
        ),
    )
