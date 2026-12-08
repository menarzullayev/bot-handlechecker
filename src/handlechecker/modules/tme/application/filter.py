"""fragment_unlisted*.jsonl → t.me filtr."""

from __future__ import annotations

import asyncio
import json
import time
from collections import Counter
from pathlib import Path
from typing import Any

from handlechecker.modules.tme.infrastructure.cache import DEFAULT_DB_PATH, TmeCache
from handlechecker.modules.tme.infrastructure.scrape import (
    USER_AGENT,
    TmeResult,
    TmeStatus,
    fetch_tme_status,
)
from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR
from handlechecker.shared.infrastructure.http import AsyncClient

DEFAULT_SOURCE = DEFAULT_DATA_DIR / "processed" / "fragment_unlisted_partial.jsonl"
MAYBE_FREE_PATH = DEFAULT_DATA_DIR / "processed" / "tme_maybe_free.jsonl"
TAKEN_PATH = DEFAULT_DATA_DIR / "processed" / "tme_taken.jsonl"
STATS_PATH = DEFAULT_DATA_DIR / "processed" / "tme_filter.stats.json"


def _load_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


async def _writer(
    write_queue: asyncio.Queue[TmeResult | None],
    cache: TmeCache,
    *,
    batch_size: int = 500,
) -> None:
    batch: list[TmeResult] = []
    while True:
        try:
            item = await asyncio.wait_for(write_queue.get(), timeout=0.25)
        except TimeoutError:
            if batch:
                await asyncio.to_thread(cache.put_many, batch)
                await asyncio.to_thread(cache.commit)
                batch = []
            continue
        try:
            if item is None:
                if batch:
                    await asyncio.to_thread(cache.put_many, batch)
                    await asyncio.to_thread(cache.commit)
                return
            batch.append(item)
            if len(batch) >= batch_size:
                await asyncio.to_thread(cache.put_many, batch)
                await asyncio.to_thread(cache.commit)
                batch = []
        finally:
            write_queue.task_done()


async def _worker(
    queue: asyncio.Queue[str | None],
    client: AsyncClient,
    write_queue: asyncio.Queue[TmeResult | None],
) -> None:
    while True:
        username = await queue.get()
        try:
            if username is None:
                return
            result = await fetch_tme_status(client, username)
            await write_queue.put(result)
        finally:
            queue.task_done()


async def run_tme_filter(
    *,
    source: Path | None = None,
    maybe_free_dest: Path | None = None,
    taken_dest: Path | None = None,
    workers: int = 32,
    limit: int | None = None,
    resume: bool = True,
) -> dict[str, Any]:
    source = source or DEFAULT_SOURCE
    maybe_free_dest = maybe_free_dest or MAYBE_FREE_PATH
    taken_dest = taken_dest or TAKEN_PATH
    maybe_free_dest.parent.mkdir(parents=True, exist_ok=True)

    rows = _load_rows(source)
    if limit is not None:
        rows = rows[:limit]

    cache = TmeCache()
    known = cache.known_usernames() if resume else set()
    todo = [row["username"] for row in rows if row["username"] not in known]

    started = time.time()
    work_queue: asyncio.Queue[str | None] = asyncio.Queue()
    write_queue: asyncio.Queue[TmeResult | None] = asyncio.Queue()
    for u in todo:
        work_queue.put_nowait(u)
    for _ in range(workers):
        work_queue.put_nowait(None)

    writer_task = asyncio.create_task(_writer(write_queue, cache))
    async with AsyncClient(
        headers={"User-Agent": USER_AGENT, "Accept-Language": "en"},
        timeout=15.0,
        follow_redirects=True,
        max_connections=workers + 4,
    ) as client:
        tasks = [
            asyncio.create_task(_worker(work_queue, client, write_queue)) for _ in range(workers)
        ]
        await work_queue.join()
        await asyncio.gather(*tasks)
        await write_queue.put(None)
        await write_queue.join()
        await writer_task

    cache.close()

    by_username = {row["username"]: row for row in rows}
    cache2 = TmeCache()
    status_counter: Counter[str] = Counter()
    maybe_free_rows: list[dict[str, Any]] = []
    taken_rows: list[dict[str, Any]] = []
    error_rows: list[dict[str, Any]] = []

    for username, row in by_username.items():
        result = cache2.get(username)
        if result is None:
            continue
        status_counter[result.status.value] += 1
        enriched = {
            **row,
            "tme_status": result.status.value,
            "tme_og_title": result.og_title,
            "tme_page_title": result.page_title,
            "tme_page_extra": result.page_extra,
        }
        if result.status == TmeStatus.ERROR:
            error_rows.append(enriched)
        elif result.is_maybe_free:
            maybe_free_rows.append(enriched)
        else:
            taken_rows.append(enriched)

    cache2.close()

    with maybe_free_dest.open("w", encoding="utf-8") as out:
        for row in maybe_free_rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")

    with taken_dest.open("w", encoding="utf-8") as out:
        for row in taken_rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")

    elapsed = time.time() - started
    stats = {
        "source": str(source),
        "source_total": len(rows),
        "newly_checked": len(todo),
        "elapsed_sec": round(elapsed, 1),
        "workers": workers,
        "by_status": dict(status_counter),
        "maybe_free_kept": len(maybe_free_rows),
        "taken_filtered": len(taken_rows),
        "errors": len(error_rows),
        "maybe_free_dest": str(maybe_free_dest),
        "taken_dest": str(taken_dest),
        "cache_db": str(DEFAULT_DB_PATH),
    }
    STATS_PATH.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return stats
