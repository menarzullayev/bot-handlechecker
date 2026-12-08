"""username_candidates.jsonl → Fragment filtr."""

from __future__ import annotations

import asyncio
import json
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from handlechecker.modules.fragment.infrastructure.cache import DEFAULT_DB_PATH, FragmentCache
from handlechecker.modules.fragment.infrastructure.scrape import (
    FRAGMENT_HTTP_TIMEOUT,
    USER_AGENT,
    WORKER_TIMEOUT_SEC,
    FragmentApiSession,
    FragmentResult,
    FragmentStatus,
    bootstrap_fragment_session,
    fetch_fragment_status,
)
from handlechecker.modules.words.application.pipeline import CANDIDATES_PATH
from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR
from handlechecker.shared.infrastructure.http import AsyncClient

UNLISTED_PATH = DEFAULT_DATA_DIR / "processed" / "fragment_unlisted.jsonl"
FILTERED_PATH = DEFAULT_DATA_DIR / "processed" / "fragment_filtered.jsonl"
STATS_PATH = DEFAULT_DATA_DIR / "processed" / "fragment_filter.stats.json"
PROGRESS_PATH = DEFAULT_DATA_DIR / "processed" / "fragment_filter.progress.json"

# Har batch yangi HTTP client — stale keepalive ulanishlari qotishining oldini oladi
DEFAULT_BATCH_SIZE = 100
BATCH_TIMEOUT_SEC = 90.0


def _load_candidates(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


async def _writer(
    write_queue: asyncio.Queue[FragmentResult | None],
    cache: FragmentCache,
    *,
    batch_size: int = 500,
    on_written: Callable[[int], None] | None = None,
) -> None:
    batch: list[FragmentResult] = []
    total_written = 0
    while True:
        try:
            item = await asyncio.wait_for(write_queue.get(), timeout=0.25)
        except TimeoutError:
            if batch:
                await asyncio.to_thread(cache.put_many, batch)
                await asyncio.to_thread(cache.commit)
                total_written += len(batch)
                if on_written:
                    on_written(total_written)
                batch = []
            continue

        try:
            if item is None:
                if batch:
                    await asyncio.to_thread(cache.put_many, batch)
                    await asyncio.to_thread(cache.commit)
                    total_written += len(batch)
                    if on_written:
                        on_written(total_written)
                return
            batch.append(item)
            if len(batch) >= batch_size:
                await asyncio.to_thread(cache.put_many, batch)
                await asyncio.to_thread(cache.commit)
                total_written += len(batch)
                if on_written:
                    on_written(total_written)
                batch = []
        finally:
            write_queue.task_done()


async def _worker(
    queue: asyncio.Queue[str | None],
    client: AsyncClient,
    session: FragmentApiSession,
    write_queue: asyncio.Queue[FragmentResult | None],
) -> None:
    while True:
        username = await queue.get()
        try:
            if username is None:
                return
            task = asyncio.create_task(
                fetch_fragment_status(client, username, session=session, retries=1),
            )
            try:
                result = await asyncio.wait_for(task, timeout=WORKER_TIMEOUT_SEC)
            except TimeoutError:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError, Exception:
                    pass
                result = FragmentResult(
                    username=username,
                    status=FragmentStatus.ERROR,
                    error=f"timeout_{int(WORKER_TIMEOUT_SEC)}s",
                )
            except Exception as exc:
                result = FragmentResult(
                    username=username,
                    status=FragmentStatus.ERROR,
                    error=type(exc).__name__,
                )
            try:
                await asyncio.wait_for(write_queue.put(result), timeout=10.0)
            except TimeoutError:
                pass
            await asyncio.sleep(0.12)
        finally:
            queue.task_done()


def _drain_work_queue(queue: asyncio.Queue[str | None]) -> None:
    while True:
        try:
            queue.get_nowait()
        except asyncio.QueueEmpty:
            break
        else:
            queue.task_done()


async def _run_fragment_batch(
    batch: list[str],
    cache: FragmentCache,
    *,
    workers: int,
    batch_timeout: float = BATCH_TIMEOUT_SEC,
) -> bool:
    """Bitta batch — yangi HTTP client. False = vaqt tugadi, qolganlar keyingi aylana."""
    if not batch:
        return True

    work_queue: asyncio.Queue[str | None] = asyncio.Queue()
    write_queue: asyncio.Queue[FragmentResult | None] = asyncio.Queue()
    for u in batch:
        work_queue.put_nowait(u)
    for _ in range(workers):
        work_queue.put_nowait(None)

    writer_task = asyncio.create_task(_writer(write_queue, cache))
    worker_tasks: list[asyncio.Task[None]] = []
    timed_out = False

    async with AsyncClient(
        headers={"User-Agent": USER_AGENT, "Accept-Language": "en"},
        timeout=FRAGMENT_HTTP_TIMEOUT,
        follow_redirects=True,
        max_connections=workers + 2,
        force_close=True,
    ) as client:
        try:
            session = await asyncio.wait_for(
                bootstrap_fragment_session(client),
                timeout=WORKER_TIMEOUT_SEC,
            )
            worker_tasks = [
                asyncio.create_task(_worker(work_queue, client, session, write_queue))
                for _ in range(workers)
            ]

            async def _wait_workers() -> None:
                await asyncio.gather(*worker_tasks)

            await asyncio.wait_for(_wait_workers(), timeout=batch_timeout)
        except TimeoutError:
            timed_out = True
            for t in worker_tasks:
                t.cancel()
            await asyncio.gather(*worker_tasks, return_exceptions=True)
            _drain_work_queue(work_queue)
        finally:
            await write_queue.put(None)
            await writer_task

    return not timed_out


def _write_progress(
    *,
    source: str,
    source_total: int,
    cached: int,
    remaining: int,
    batch_done: int,
    elapsed_sec: float,
    workers: int,
    batch_size: int,
    batch_timeouts: int = 0,
) -> None:
    payload = {
        "source": source,
        "source_total": source_total,
        "cached": cached,
        "remaining": remaining,
        "batch_done": batch_done,
        "elapsed_sec": round(elapsed_sec, 1),
        "workers": workers,
        "batch_size": batch_size,
        "batch_timeouts": batch_timeouts,
        "api": "searchAuctions",
    }
    PROGRESS_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


async def run_fragment_filter(
    *,
    source: Path | None = None,
    unlisted_dest: Path | None = None,
    filtered_dest: Path | None = None,
    workers: int = 12,
    limit: int | None = None,
    resume: bool = True,
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> dict[str, Any]:
    source = source or CANDIDATES_PATH
    unlisted_dest = unlisted_dest or UNLISTED_PATH
    filtered_dest = filtered_dest or FILTERED_PATH
    unlisted_dest.parent.mkdir(parents=True, exist_ok=True)

    candidates = _load_candidates(source)
    if limit is not None:
        candidates = candidates[:limit]

    candidate_set = {row["username"] for row in candidates}
    cache = FragmentCache()
    started = time.time()
    batch_timeouts = 0
    batches_run = 0
    initial_known = len(cache.known_usernames() & candidate_set) if resume else 0

    while True:
        all_known = cache.known_usernames() if resume else set()
        todo = [row["username"] for row in candidates if row["username"] not in all_known]
        if not todo:
            break
        batch = todo[:batch_size]
        batches_run += 1
        ok = await _run_fragment_batch(batch, cache, workers=workers)
        if not ok:
            batch_timeouts += 1
        cached_now = len(all_known & candidate_set) + (
            len(batch) if ok else sum(1 for u in batch if cache.get(u) is not None)
        )
        # cached_now: yangilangan ro'yxat
        all_known_after = cache.known_usernames() if resume else set()
        cached_now = len(all_known_after & candidate_set)
        _write_progress(
            source=str(source),
            source_total=len(candidates),
            cached=cached_now,
            remaining=len(candidates) - cached_now,
            batch_done=len(batch),
            elapsed_sec=time.time() - started,
            workers=workers,
            batch_size=batch_size,
            batch_timeouts=batch_timeouts,
        )

    cache.close()

    cache2 = FragmentCache()
    status_counter: Counter[str] = Counter()
    filtered_by_status: Counter[str] = Counter()
    unlisted_rows: list[dict[str, Any]] = []
    filtered_rows: list[dict[str, Any]] = []
    error_rows: list[dict[str, Any]] = []

    for row in candidates:
        u = row["username"]
        result = cache2.get(u)
        if result is None:
            continue
        status_counter[result.status.value] += 1
        enriched = {
            **row,
            "fragment_status": result.status.value,
            "fragment_raw": result.raw_status,
            "fragment_min_bid_ton": result.min_bid_ton,
        }
        if result.status == FragmentStatus.ERROR:
            error_rows.append(enriched)
        elif result.is_unlisted:
            unlisted_rows.append(enriched)
        elif result.should_filter:
            filtered_rows.append(enriched)
            filtered_by_status[result.status.value] += 1
        else:
            filtered_rows.append(enriched)

    final_known = len(cache2.known_usernames() & candidate_set)
    cache2.close()

    with unlisted_dest.open("w", encoding="utf-8") as out:
        for row in unlisted_rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")

    with filtered_dest.open("w", encoding="utf-8") as out:
        for row in filtered_rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")

    elapsed = time.time() - started
    newly_checked = final_known - initial_known if resume else final_known
    stats = {
        "source": str(source),
        "source_total": len(candidates),
        "newly_checked": max(newly_checked, 0),
        "elapsed_sec": round(elapsed, 1),
        "workers": workers,
        "batch_size": batch_size,
        "batches": batches_run,
        "batch_timeouts": batch_timeouts,
        "api": "searchAuctions",
        "by_status": dict(status_counter),
        "filtered_by_status": dict(filtered_by_status),
        "unlisted_kept": len(unlisted_rows),
        "filtered_out": len(filtered_rows),
        "errors": len(error_rows),
        "unlisted_dest": str(unlisted_dest),
        "filtered_dest": str(filtered_dest),
        "cache_db": str(DEFAULT_DB_PATH),
    }
    STATS_PATH.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    PROGRESS_PATH.write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return stats
