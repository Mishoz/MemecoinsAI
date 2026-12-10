#!/usr/bin/env python3
"""pump_sniffer.py — real-time pump detection via bonding-curve subscriptions.

pumpfun_scanner.py re-examines each tracked token only every ``--reanalyze-sec``
(default 45 s), so a token that pumps in *seconds* can slip through between
snapshots. This daemon closes that gap. It subscribes to the **bonding-curve
account** of every fresh pump.fun launch over a Solana WebSocket
(``accountSubscribe``) and watches the SOL reserves update push-style, flagging
rapid inflows (pumps) and bonding-curve completions (graduations) in
near-real-time.

Pipeline (validated live 2026-12-09 against mainnet):

    PumpPortal subscribeNewToken
      -> getTransaction(signature)  -> decode CreateEvent -> bonding_curve addr
      -> publicnode accountSubscribe(bonding_curve)
      -> parse reserves on each push -> detect rapid real-SOL rise -> alert.

BondingCurve account layout (verified): 8-byte discriminator, then five u64 LE
reserves (virtual_token, virtual_sol, real_token, real_sol, total_supply) and a
``complete`` bool at offset 48.

READ-ONLY research tool: it detects and reports; it never trades. Alert text is
framed as a research observation, never a buy signal.

Usage:
    ./venv/bin/python pump_sniffer.py                 # log-only, conservative
    ./venv/bin/python pump_sniffer.py --alert         # also push to Telegram
    ./venv/bin/python pump_sniffer.py --dry-run       # print config, exit
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import binascii
import json
import logging
import struct
import sys
import time
from collections import OrderedDict, deque
from pathlib import Path

try:
    import websockets
except ImportError:  # pragma: no cover — dependency guard
    print("pump_sniffer.py requires the 'websockets' package", file=sys.stderr)
    raise

# Reuse the scanner's tested, side-effect-free helpers.
from pumpfun_scanner import (
    DEFAULT_RPC,
    PORTAL_WS_URL,
    SolanaRPC,
    decode_create_event,
    is_pump_mint,
    looks_like_tokenized_stock,
)
# Creator/deployer reputation (F18-F20): tag alerts from known serial-rug
# deployers. Read-only consultation of a store built from launch outcomes.
from creator_history import CreatorHistory

logger = logging.getLogger("pump_sniffer")

ALERT_LOG = Path(__file__).resolve().parent / "data" / "pump_alerts.log"
# Fine-grained launch-era trajectory store (T40): one JSON line per bonding-curve
# reserve push, so the sub-poll launch era that F61 showed unreachable
# retrospectively for graduates is retained instead of discarded with the
# in-memory deque. Gitignored (data/), append-only, read-only research output.
TRAJ_LOG = Path(__file__).resolve().parent / "data" / "pump_trajectories.jsonl"
# Launch outcomes written by launch_tracker.py; source for creator reputation.
OUTCOMES = Path(__file__).resolve().parent / "data" / "launch_outcomes.jsonl"
# publicnode's WS endpoint mirrors its HTTPS RPC host.
DEFAULT_WS = "wss://solana-rpc.publicnode.com"


def parse_bonding_account(data_b64: str) -> dict | None:
    """Decode a pump.fun BondingCurve account from base64. Pure — tested offline."""
    try:
        data = base64.b64decode(data_b64)
    except (ValueError, binascii.Error):
        return None
    if len(data) < 49:
        return None
    v_token, v_sol, r_token, r_sol, supply = struct.unpack_from("<QQQQQ", data, 8)
    return {"v_token": v_token, "v_sol": v_sol, "real_token": r_token,
            "real_sol": r_sol, "supply": supply, "complete": bool(data[48])}


class PumpWatcher:
    """Tracks subscribed bonding curves; detects fast SOL inflow + graduation.

    Single-threaded (asyncio) state. ``subs`` is an OrderedDict keyed by bonding
    curve in last-activity order, so the first item is the eviction candidate.
    """

    def __init__(self, pump_sol: float, window_sec: float, cooldown_sec: float,
                 max_subs: int, min_grad_sol: float = 10.0):
        self.pump_sol = pump_sol
        self.window_sec = window_sec
        self.cooldown_sec = cooldown_sec
        self.max_subs = max_subs
        # Graduation sanity floor (mirrors pumpfun_scanner.MIN_GRADUATION_SOL).
        # Buying out the bonding curve needs tens of SOL, so a complete=true flip
        # with negligible real_sol is an ANOMALOUS account (stale/reused curve),
        # not a real graduation. Guarded so false positives don't pollute alerts.
        self.min_grad_sol = min_grad_sol
        self.subs: "OrderedDict[str, dict]" = OrderedDict()
        self.sub_to_bc: dict[int, str] = {}     # ws subscription id -> bonding curve
        self.req_to_bc: dict[int, str] = {}     # request id -> bonding curve
        self.alerted: dict[str, float] = {}     # mint -> last pump alert ts
        self.graduated: set[str] = set()        # mints already reported graduated
        # T40 trajectory persistence hook: set by main() to a TrajLogger.log.
        # Fired on every reserve push and on LRU eviction; must never raise
        # (detection must not depend on logging). Pure by default (None).
        self.on_traj = None

    def add(self, bonding_curve: str, mint: str, symbol: str,
            creator: str = "") -> str | None:
        """Register a bonding curve; evict the least-recently-active if full.

        Returns the evicted bonding curve (so the caller can unsubscribe), or None.
        """
        evicted = None
        if bonding_curve in self.subs:
            self.subs.move_to_end(bonding_curve)
            return None
        while len(self.subs) >= self.max_subs:
            evicted_bc, evicted_st = self.subs.popitem(last=False)
            evicted = evicted_bc
            self.sub_to_bc = {k: v for k, v in self.sub_to_bc.items() if v != evicted_bc}
            # T40: persist the trajectory of the curve we are dropping, so an
            # evicted launch is not lost silently. Fail-open like all hooks.
            if self.on_traj is not None:
                try:
                    self.on_traj(evicted_st, evicted_bc, {"ev": "evict"})
                except Exception:  # noqa: BLE001 — logging must never break detection
                    pass
            break
        self.subs[bonding_curve] = {
            "mint": mint, "symbol": symbol, "creator": creator,
            "hist": deque(maxlen=2048),   # (ts, real_sol, v_sol, complete)
            "sub_id": None, "was_complete": False,
        }
        return evicted

    def note_sub(self, req_id: int, sub_id: int) -> None:
        bc = self.req_to_bc.pop(req_id, None)
        if bc is None:
            return
        if bc in self.subs:
            self.subs[bc]["sub_id"] = sub_id
            self.sub_to_bc[sub_id] = bc

    def on_update(self, sub_id: int, real_sol: int, v_sol: int,
                  complete: bool, ts: float) -> dict | None:
        bc = self.sub_to_bc.get(sub_id)
        if bc is None or bc not in self.subs:
            return None
        st = self.subs[bc]
        self.subs.move_to_end(bc)  # LRU by last activity
        st["hist"].append((ts, real_sol, v_sol, complete))
        # T40: persist every reserve push (the fine-grained launch era).
        # Fail-open: detection must never depend on logging.
        if self.on_traj is not None:
            try:
                self.on_traj(st, bc, None)
            except Exception:  # noqa: BLE001
                pass
        # graduation: complete flips 0 -> 1
        if complete and not st["was_complete"] and st["mint"] not in self.graduated:
            st["was_complete"] = True
            real_sol_lamports = real_sol
            if real_sol_lamports / 1e9 >= self.min_grad_sol:
                self.graduated.add(st["mint"])
                return {"kind": "graduation", "mint": st["mint"], "symbol": st["symbol"],
                        "creator": st.get("creator", ""),
                        "bonding_curve": bc, "real_sol": real_sol_lamports / 1e9, "ts": ts}
            # complete flipped but reserves are negligible -> anomalous account,
            # not a real graduation. Record it as such (no graduated-set insert).
            return {"kind": "grad_anomaly", "mint": st["mint"], "symbol": st["symbol"],
                    "creator": st.get("creator", ""),
                    "bonding_curve": bc, "real_sol": real_sol_lamports / 1e9, "ts": ts}
        return self._check_pump(bc, st, ts)

    def _check_pump(self, bc: str, st: dict, ts: float) -> dict | None:
        hist = st["hist"]
        if len(hist) < 2:
            return None
        cutoff = ts - self.window_sec
        base = None
        for sample in hist:
            if sample[0] >= cutoff:
                base = sample
                break
        if base is None:
            return None
        _, base_rs, _, _ = base
        _, now_rs, now_vs, _ = hist[-1]
        rise = (now_rs - base_rs) / 1e9
        if rise < self.pump_sol:
            return None
        mint = st["mint"]
        if ts - self.alerted.get(mint, 0.0) < self.cooldown_sec:
            return None
        self.alerted[mint] = ts
        return {"kind": "pump", "mint": mint, "symbol": st["symbol"],
                "creator": st.get("creator", ""),
                "bonding_curve": bc, "rise_sol": round(rise, 3),
                "window_sec": round(ts - base[0], 1),
                "real_sol": round(now_rs / 1e9, 3), "v_sol": round(now_vs / 1e9, 3),
                "ts": ts}


def format_event(ev: dict, tag: str = "") -> str:
    ts = time.strftime("%H:%M:%S", time.gmtime(ev["ts"]))
    if ev["kind"] == "graduation":
        return (f"[GRADUATION] {ev['symbol']} completed its bonding curve at {ts} UTC "
                f"(real_sol={ev['real_sol']:.2f}) mint={ev['mint']}{tag} [research/dry-run]")
    if ev["kind"] == "grad_anomaly":
        return (f"[GRAD-ANOMALY] {ev['symbol']} flipped complete at {ts} UTC but real_sol="
                f"{ev['real_sol']:.2f} < floor -> anomalous account, NOT a real "
                f"graduation; mint={ev['mint']}{tag} [research/dry-run]")
    return (f"[PUMP-WATCH] {ev['symbol']} real-SOL +{ev['rise_sol']:.2f} in "
            f"{ev['window_sec']:.0f}s -> {ev['real_sol']:.2f} SOL "
            f"(v_sol={ev['v_sol']:.2f}) at {ts} UTC mint={ev['mint']}{tag} [research/dry-run]")


def creator_tag(ev: dict, creator_hist: "CreatorHistory | None") -> str:
    """Research marker for known serial-rug deployers (F18-F20). Pure — testable.

    Returns ' [serial-rug-creator]' when the event's creator is already on record
    with >= SERIAL_RUG_MIN_LAUNCHES prior launches and zero graduates, else ''.
    Fails open: a missing creator or history never suppresses or breaks detection.
    """
    creator = ev.get("creator") or ""
    if not creator or creator_hist is None:
        return ""
    try:
        if creator_hist.is_serial_rug(creator):
            return " [serial-rug-creator]"
    except Exception:  # noqa: BLE001 — tagging must never break detection
        return ""
    return ""


def emit_alert(ev: dict, alert: bool, creator_hist: "CreatorHistory | None" = None) -> None:
    line = format_event(ev, creator_tag(ev, creator_hist))
    logger.info("%s", line)
    try:
        ALERT_LOG.parent.mkdir(parents=True, exist_ok=True)
        with ALERT_LOG.open("a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " " + line + "\n")
    except OSError as e:  # noqa: PERF203
        logger.warning("alert log write failed: %s", e)
    if alert:
        try:
            from alerts import TelegramAlerter
            TelegramAlerter().send(line)
        except Exception as e:  # noqa: BLE001
            logger.warning("telegram alert failed: %s", e)


class TrajLogger:
    """Append-only JSONL writer for launch-era bonding-curve trajectories (T40).

    One row per reserve push: ``{ts, iso, mint, symbol, creator, bonding_curve,
    real_sol, v_sol, complete}`` (SOL units). Eviction rows carry
    ``"ev": "evict"`` plus ``n_samples`` so analysts can tell a truncated
    trajectory from a complete one. Buffered (flush every ``flush_rows`` rows or
    ``flush_sec`` seconds) to keep the write path off the WS hot loop. Never
    raises: trajectory logging must not break detection.
    """

    def __init__(self, path: Path = TRAJ_LOG, flush_rows: int = 200,
                 flush_sec: float = 5.0):
        self.path = path
        self.flush_rows = flush_rows
        self.flush_sec = flush_sec
        self._buf: list[str] = []
        self._last_flush = time.monotonic()
        self.rows = 0
        # Rows skipped because the curve was never sampled (empty hist) —
        # e.g. an LRU eviction of a subscribed-but-undecoded account.
        self.skipped = 0

    def log(self, st: dict, bonding_curve: str, extra: dict | None = None) -> None:
        """Callback shape matching PumpWatcher.on_traj. ``extra`` marks evict rows."""
        try:
            if not st["hist"]:
                # Never-sampled curve: there is no trajectory to persist.
                # Live 2026-12-10: evicting such a curve raised "deque index
                # out of range" on st["hist"][-1]; skip and count instead.
                self.skipped += 1
                return
            ts, real_sol, v_sol, complete = st["hist"][-1]
            row = {
                "ts": ts,
                "iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts)),
                "mint": st["mint"], "symbol": st["symbol"],
                "creator": st.get("creator", ""),
                "bonding_curve": bonding_curve,
                "real_sol": round(real_sol / 1e9, 6),
                "v_sol": round(v_sol / 1e9, 6),
                "complete": bool(complete),
                "n_samples": len(st["hist"]),
            }
            if extra:
                row.update(extra)
            self._buf.append(json.dumps(row, separators=(",", ":")))
            self.rows += 1
            due = (len(self._buf) >= self.flush_rows
                   or time.monotonic() - self._last_flush >= self.flush_sec)
            if due:
                self.flush()
        except Exception as e:  # noqa: BLE001 — logging must never break detection
            logger.warning("traj log row failed: %s", e)

    def flush(self) -> None:
        if not self._buf:
            self._last_flush = time.monotonic()
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write("\n".join(self._buf) + "\n")
        except OSError as e:  # noqa: PERF203
            logger.warning("traj log write failed: %s", e)
        finally:
            self._buf.clear()
            self._last_flush = time.monotonic()


async def portal_task(watcher: PumpWatcher, queue: asyncio.Queue, rpc: SolanaRPC,
                      stop: asyncio.Event) -> None:
    """PumpPortal new-token feed -> decode bonding curve -> enqueue for subscribe."""
    backoff = 1.0
    while not stop.is_set():
        try:
            async with websockets.connect(PORTAL_WS_URL, open_timeout=15,
                                          ping_interval=20, ping_timeout=30) as ws:
                logger.info("portal connected")
                backoff = 1.0
                await ws.send(json.dumps({"method": "subscribeNewToken"}))
                while not stop.is_set():
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=15)
                    except asyncio.TimeoutError:
                        continue
                    try:
                        msg = json.loads(raw)
                    except ValueError:
                        continue
                    mint = msg.get("mint")
                    sig = msg.get("signature")
                    if msg.get("txType") not in (None, "create") or not mint or not sig:
                        continue
                    if not is_pump_mint(mint):
                        continue
                    name = msg.get("name") or ""
                    symbol = msg.get("symbol") or ""
                    if looks_like_tokenized_stock(name, symbol):
                        continue
                    # Deployer wallet (creator) — used for reputation tagging (F18-F20).
                    creator = msg.get("traderPublicKey") or ""
                    ev = await asyncio.to_thread(_decode_bonding, rpc, sig)
                    if not ev:
                        continue
                    if queue.full():
                        try:
                            queue.get_nowait()
                        except asyncio.QueueEmpty:
                            pass
                    queue.put_nowait((ev["bonding_curve"], ev["mint"], ev["symbol"],
                                      creator))
                    logger.debug("queued %s (%s) bc=%s", symbol, mint[:8],
                                 ev["bonding_curve"][:8])
        except (websockets.exceptions.WebSocketException, OSError) as e:
            logger.warning("portal WS error: %s; reconnect in %.0fs", e, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30.0)
        except asyncio.CancelledError:
            return


def _decode_bonding(rpc: SolanaRPC, sig: str, tries: int = 6) -> dict | None:
    """getTransaction(sig) -> first CreateEvent -> decode. Blocking (run in thread)."""
    for _ in range(tries):
        tx = rpc.call("getTransaction",
                      [sig, {"maxSupportedTransactionVersion": 1}])
        if isinstance(tx, dict):
            for log in (tx.get("meta") or {}).get("logMessages") or []:
                if not log.startswith("Program data: "):
                    continue
                try:
                    payload = base64.b64decode(log.split(": ", 1)[1])
                except (ValueError, binascii.Error):
                    continue
                ev = decode_create_event(payload)
                if ev:
                    return ev
        time.sleep(1.2)
    return None


async def subscriber_task(watcher: PumpWatcher, queue: asyncio.Queue,
                          ws_url: str, stop: asyncio.Event, alert: bool,
                          creator_hist: "CreatorHistory | None" = None) -> None:
    """publicnode WS: subscribe bonding curves, consume reserve pushes, alert."""
    backoff = 1.0
    req_id = 0
    while not stop.is_set():
        try:
            async with websockets.connect(ws_url, open_timeout=15, ping_interval=20,
                                          ping_timeout=30, max_size=2 ** 23) as ws:
                logger.info("subscriber connected (%s)", ws_url)
                backoff = 1.0
                watcher.sub_to_bc.clear()
                watcher.req_to_bc.clear()
                # resubscribe to everything still tracked
                for bc in list(watcher.subs):
                    st = watcher.subs[bc]
                    req_id += 1
                    watcher.req_to_bc[req_id] = bc
                    await ws.send(json.dumps({"jsonrpc": "2.0", "id": req_id,
                        "method": "accountSubscribe",
                        "params": [bc, {"encoding": "base64", "commitment": "confirmed"}]}))
                while not stop.is_set():
                    # drain new bonding curves (bounded batch)
                    for _ in range(25):
                        if queue.empty():
                            break
                        bc, mint, symbol, creator = queue.get_nowait()
                        evicted = watcher.add(bc, mint, symbol, creator)
                        if evicted is not None:
                            old = watcher.subs.get(evicted)
                            old_sub = (old or {}).get("sub_id")
                            if old_sub is not None:
                                await ws.send(json.dumps({"jsonrpc": "2.0", "id": 0,
                                    "method": "accountUnsubscribe", "params": [old_sub]}))
                        req_id += 1
                        watcher.req_to_bc[req_id] = bc
                        await ws.send(json.dumps({"jsonrpc": "2.0", "id": req_id,
                            "method": "accountSubscribe",
                            "params": [bc, {"encoding": "base64", "commitment": "confirmed"}]}))
                    # read one push
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
                    except asyncio.TimeoutError:
                        continue
                    try:
                        msg = json.loads(raw)
                    except ValueError:
                        continue
                    if "id" in msg and "result" in msg and isinstance(msg["result"], int):
                        watcher.note_sub(int(msg["id"]), int(msg["result"]))
                        continue
                    params = msg.get("params")
                    if not isinstance(params, dict):
                        continue
                    sub_id = params.get("subscription")
                    value = (params.get("result") or {}).get("value")
                    if sub_id is None or not value or not value.get("data"):
                        continue
                    parsed = parse_bonding_account(value["data"][0])
                    if not parsed:
                        continue
                    ev = watcher.on_update(sub_id, parsed["real_sol"], parsed["v_sol"],
                                           parsed["complete"], time.time())
                    if ev:
                        emit_alert(ev, alert=alert, creator_hist=creator_hist)
        except (websockets.exceptions.WebSocketException, OSError) as e:
            logger.warning("subscriber WS error: %s; reconnect in %.0fs", e, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30.0)
        except asyncio.CancelledError:
            return


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Real-time pump.fun pump/graduation detector via bonding-curve "
                    "account subscriptions (read-only research).")
    p.add_argument("--rpc", default=DEFAULT_RPC, help="HTTPS RPC for getTransaction")
    p.add_argument("--ws-url", default=DEFAULT_WS, help="Solana WS for accountSubscribe")
    p.add_argument("--max-subs", type=int, default=120,
                   help="max concurrent bonding-curve subscriptions (LRU eviction)")
    p.add_argument("--pump-sol", type=float, default=2.0,
                   help="min real-SOL rise within the window to flag a pump")
    p.add_argument("--pump-window", type=float, default=20.0,
                   help="sliding window (seconds) for the pump rise")
    p.add_argument("--cooldown", type=float, default=60.0,
                   help="min seconds between pump alerts per token")
    p.add_argument("--min-grad-sol", type=float, default=10.0,
                   help="real-SOL floor for a real graduation; below it the complete "
                        "flip is reported as GRAD-ANOMALY, not GRADUATION")
    p.add_argument("--duration", type=float, default=0.0,
                   help="run for N seconds then exit (0 = forever)")
    p.add_argument("--alert", action="store_true",
                   help="also push alerts to Telegram (default: log only / paused)")
    p.add_argument("--no-traj-log", action="store_true",
                   help="disable fine-grained launch-era trajectory persistence "
                        "(default: append every reserve push to data/pump_trajectories.jsonl)")
    p.add_argument("--dry-run", action="store_true", help="print config and exit")
    p.add_argument("--verbose", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S")
    if args.dry_run:
        print(json.dumps({
            "tool": "pump_sniffer", "rpc": args.rpc, "ws_url": args.ws_url,
            "max_subs": args.max_subs, "pump_sol": args.pump_sol,
            "pump_window": args.pump_window, "cooldown": args.cooldown,
            "min_grad_sol": args.min_grad_sol,
            "duration": args.duration, "alert": args.alert,
            "traj_log": (not args.no_traj_log), "traj_log_path": str(TRAJ_LOG),
            "alert_log": str(ALERT_LOG), "mode": "read-only research"}, indent=2))
        return 0
    watcher = PumpWatcher(args.pump_sol, args.pump_window, args.cooldown, args.max_subs,
                          args.min_grad_sol)
    # T40: persist fine-grained launch-era trajectories (fail-open hook).
    traj_log = None
    if not args.no_traj_log:
        traj_log = TrajLogger()
        watcher.on_traj = traj_log.log
    rpc = SolanaRPC(args.rpc)
    queue: asyncio.Queue = asyncio.Queue(maxsize=500)
    stop = asyncio.Event()

    # Creator reputation snapshot (F18-F20): built once from launch outcomes so
    # pump/graduation alerts can be tagged for known serial-rug deployers. The
    # sniffer only READS this store; launch_tracker.py owns the outcomes file.
    creator_hist = None
    try:
        creator_hist = CreatorHistory.build_from_outcomes(OUTCOMES)
        logger.info("creator history: %d creators loaded from %s",
                    len(creator_hist.records), OUTCOMES.name)
    except Exception as e:  # noqa: BLE001 — detection must not depend on tagging
        logger.warning("creator history unavailable (%s); creator tagging disabled", e)

    async def runner():
        tasks = [
            asyncio.create_task(portal_task(watcher, queue, rpc, stop)),
            asyncio.create_task(subscriber_task(watcher, queue, args.ws_url, stop,
                                                args.alert, creator_hist)),
        ]
        if traj_log is not None:
            async def traj_flusher():
                # keep the tail of a quiet buffer on disk even without 200 pushes
                while not stop.is_set():
                    await asyncio.sleep(5.0)
                    traj_log.flush()
            tasks.append(asyncio.create_task(traj_flusher()))
        if args.duration > 0:
            await asyncio.sleep(args.duration)
            stop.set()
        else:
            await stop.wait()
        await asyncio.gather(*tasks, return_exceptions=True)
        if traj_log is not None:
            traj_log.flush()

    try:
        asyncio.run(runner())
    except KeyboardInterrupt:
        stop.set()
    logger.info("stopped: %d subs tracked, %d graduated",
                len(watcher.subs), len(watcher.graduated))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())