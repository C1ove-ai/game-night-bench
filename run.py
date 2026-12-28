from __future__ import annotations

import argparse
import asyncio
import json
import random
import time
import traceback
from datetime import datetime
from pathlib import Path

from gnb.common import GameContext, Player
from gnb.llm import LLMClient, MockLLM
from gnb.models import Model, load_models, resolve_models
from gnb.registry import GAMES, roles_for
from gnb.stats import compute_stats, print_stats

ROOT = Path(__file__).resolve().parent


def schedule(models: list[Model], n_games: int, roles: list[str], rng: random.Random):
    plays = {m.uid: 0 for m in models}
    role_counts = {m.uid: {} for m in models}
    tables = []
    for _ in range(n_games):
        pool = sorted(models, key=lambda m: (plays[m.uid], rng.random()))[: len(roles)]
        remaining = pool[:]
        order = roles[:]
        rng.shuffle(order)
        order.sort(key=lambda r: roles.count(r))
        assign = {}
        for r in order:
            m = min(remaining, key=lambda m: (role_counts[m.uid].get(r, 0), rng.random()))
            assign[m.uid] = r
            remaining.remove(m)
            role_counts[m.uid][r] = role_counts[m.uid].get(r, 0) + 1
        for m in pool:
            plays[m.uid] += 1
        seats = pool[:]
        rng.shuffle(seats)
        tables.append([(m, assign[m.uid]) for m in seats])
    return tables


async def run_game(idx, table, game_name, llm, games_dir, seed, temperature, sem, progress, lang="en"):
    module = GAMES[game_name]
    async with sem:
        rng = random.Random(seed * 100_003 + idx)
        players = [Player(seat=i + 1, model=m, role=r, lang=lang) for i, (m, r) in enumerate(table)]
        ctx = GameContext(llm=llm, game_id=f"{game_name}-{idx:03d}", temperature=temperature, lang=lang)
        t0 = time.time()
        status = "ok"
        try:
            result = await module.play(ctx, players, rng)
        except Exception as e:
            status = "crashed"
            result = {"winner": None, "end_reason": f"crash: {e!r}", "traceback": traceback.format_exc()}
        record = {
            "game": game_name,
            "lang": lang,
            "game_id": ctx.game_id,
            "status": status,
            "seed": seed,
            "duration_s": round(time.time() - t0, 1),
            "players": [p.to_public() for p in players],
            **result,
            "fallbacks": ctx.fallbacks,
            "errors": ctx.errors,
            "events": ctx.events,
            "calls": ctx.calls,
        }
        (games_dir / f"game_{idx:03d}.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        progress["done"] += 1
        print(
            f"[{progress['done']}/{progress['total']}] {ctx.game_id}: {status}, winner={result.get('winner')}, "
            f"{result.get('end_reason')} | calls={len(ctx.calls)} fallbacks={ctx.fallbacks} errors={ctx.errors} "
            f"| {record['duration_s']}s",
            flush=True,
        )
        return record


async def main_async(args):
    registry = load_models(args.config, allow_mock=args.mock)
    if args.list:
        for m in registry.values():
            print(f"{m.name:<24} {m.uid}")
        return
    models = resolve_models(args.models, registry)
    roles = roles_for(args.game)
    if len(models) < len(roles):
        raise SystemExit(f"{args.game} needs at least {len(roles)} models, got {len(models)}.")

    rng = random.Random(args.seed)
    tables = schedule(models, args.games, roles, rng)
    tag = "mock" if args.mock else "live"
    run_dir = ROOT / "runs" / f"{args.game}-{args.lang}-{tag}-{datetime.now():%Y%m%d-%H%M%S}"
    games_dir = run_dir / "games"
    games_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "config.json").write_text(
        json.dumps(
            {
                "game": args.game,
                "lang": args.lang,
                "games": args.games,
                "seed": args.seed,
                "temperature": args.temperature,
                "models": [m.to_public() for m in models],
                "mock": args.mock,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )

    print(f"Running {args.games} x {args.game} with {len(models)} models -> {run_dir}", flush=True)
    llm = MockLLM(args.seed) if args.mock else LLMClient(per_model_concurrency=args.per_model)
    sem = asyncio.Semaphore(args.parallel)
    progress = {"done": 0, "total": args.games}
    try:
        records = await asyncio.gather(
            *(
                run_game(i + 1, t, args.game, llm, games_dir, args.seed, args.temperature, sem, progress, args.lang)
                for i, t in enumerate(tables)
            )
        )
    finally:
        await llm.close()

    stats = compute_stats(args.game, records)
    stats["usage"] = {k: dict(v) for k, v in llm.usage.items()}
    (run_dir / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print_stats(args.game, stats)
    print(f"\nSaved run to {run_dir}")


def main():
    ap = argparse.ArgumentParser(description="Game Night Bench")
    ap.add_argument("--game", choices=list(GAMES), default="undercover")
    ap.add_argument("--models", default="all", help="comma-separated names/ids/fragments, or 'all'")
    ap.add_argument("--lang", choices=["en", "zh"], default="en", help="game language")
    ap.add_argument("--games", type=int, default=20)
    ap.add_argument("--parallel", type=int, default=4, help="games running concurrently")
    ap.add_argument("--per-model", type=int, default=3, help="max concurrent requests per model")
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--mock", action="store_true", help="offline random agents (no API calls)")
    ap.add_argument("--config", default=None, help="path to models.json")
    ap.add_argument("--list", action="store_true")
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
