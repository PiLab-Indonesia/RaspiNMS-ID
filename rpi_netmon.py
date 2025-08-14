#!/usr/bin/env python3
"""
Raspberry Pi Network Monitoring System Indonesia
Single-file Python script for:
- Host discovery via ping sweep
- Port scanning for critical services
- Bandwidth monitoring
- SQLite logging
- HTTP JSON API
- Optional Telegram alerts
"""

import asyncio
import ipaddress
import psutil
import aiosqlite
import socket
import time
import requests
from aiohttp import web
from datetime import datetime

CONFIG = {
    "ip_ranges": ["192.168.1.0/24"],
    "scan_interval": 60,
    "port_check": [22, 80, 443],
    "port_timeout": 1.5,
    "concurrency": 200,
    "bandwidth_check_interval": 5,
    "bandwidth_threshold_bytes_s": 2_000_000,
    "telegram_bot_token": "",
    "telegram_chat_id": "",
    "http_listen": ("0.0.0.0", 8080),
    "database": "netmon.db",
    "hostname": "RPI-NETMON-ID",
}

def now_ts(): return int(time.time())
def ts_human(ts=None): return datetime.fromtimestamp(ts or now_ts()).strftime("%Y-%m-%d %H:%M:%S")

def telegram_send(text):
    if not CONFIG["telegram_bot_token"] or not CONFIG["telegram_chat_id"]:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{CONFIG['telegram_bot_token']}/sendMessage",
            json={"chat_id": CONFIG["telegram_chat_id"], "text": text},
            timeout=5
        )
    except Exception as e:
        print("Telegram error:", e)

async def init_db():
    db = await aiosqlite.connect(CONFIG["database"])
    await db.execute("""CREATE TABLE IF NOT EXISTS hosts (
        ip TEXT PRIMARY KEY, last_seen INTEGER, is_up INTEGER, last_change INTEGER)""")
    await db.execute("""CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, ip TEXT, type TEXT, detail TEXT)""")
    await db.commit()
    return db

async def ping_host(ip):
    proc = await asyncio.create_subprocess_exec(
        "ping", "-c", "1", "-W", "1", ip,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL
    )
    await proc.wait()
    return proc.returncode == 0

async def check_port(ip, port):
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(ip, port), timeout=CONFIG["port_timeout"])
        writer.close()
        await writer.wait_closed()
        return True
    except:
        return False

async def update_host_state(db, ip, is_up):
    ts = now_ts()
    async with db.execute("SELECT is_up FROM hosts WHERE ip=?", (ip,)) as cur:
        row = await cur.fetchone()
    if row is None:
        await db.execute("INSERT INTO hosts VALUES (?, ?, ?, ?)", (ip, ts if is_up else None, int(is_up), ts))
        if is_up:
            await db.execute("INSERT INTO events (ts, ip, type, detail) VALUES (?, ?, ?, ?)",
                             (ts, ip, "up", "first_seen"))
            telegram_send(f"[{CONFIG['hostname']}] Host UP: {ip}")
    elif row[0] != int(is_up):
        await db.execute("UPDATE hosts SET is_up=?, last_seen=?, last_change=? WHERE ip=?",
                         (int(is_up), ts if is_up else None, ts, ip))
        event_type = "up" if is_up else "down"
        await db.execute("INSERT INTO events (ts, ip, type, detail) VALUES (?, ?, ?, ?)",
                         (ts, ip, event_type, "state_change"))
        telegram_send(f"[{CONFIG['hostname']}] Host {event_type.upper()}: {ip}")
    elif is_up:
        await db.execute("UPDATE hosts SET last_seen=? WHERE ip=?", (ts, ip))
    await db.commit()

async def discover_ips():
    sem = asyncio.Semaphore(CONFIG["concurrency"])
    ips = [str(ip) for cidr in CONFIG["ip_ranges"] for ip in ipaddress.ip_network(cidr).hosts()]
    results = {}
    async def worker(ip):
        async with sem:
            results[ip] = await ping_host(ip)
    await asyncio.gather(*[worker(ip) for ip in ips])
    return results

class BandwidthMonitor:
    def __init__(self):
        self.last = psutil.net_io_counters(pernic=True)
        self.last_ts = time.time()
    def sample(self):
        cur = psutil.net_io_counters(pernic=True)
        now = time.time()
        res = {}
        for nic, counters in cur.items():
            prev = self.last.get(nic)
            if prev:
                dt = now - self.last_ts
                tx = (counters.bytes_sent - prev.bytes_sent) / dt
                rx = (counters.bytes_recv - prev.bytes_recv) / dt
                res[nic] = {"tx": int(tx), "rx": int(rx)}
        self.last, self.last_ts = cur, now
        return res

async def make_app(db, cache):
    app = web.Application()
    async def status(_):
        hosts = []
        async with db.execute("SELECT * FROM hosts") as cur:
            async for ip, last_seen, is_up, last_change in cur:
                hosts.append({
                    "ip": ip, "last_seen": ts_human(last_seen) if last_seen else None,
                    "is_up": bool(is_up), "last_change": ts_human(last_change)
                })
        return web.json_response({"hostname": CONFIG["hostname"], "hosts": hosts, "bandwidth": cache["bw"]})
    async def events(_):
        evs = []
        async with db.execute("SELECT ts, ip, type, detail FROM events ORDER BY ts DESC LIMIT 50") as cur:
            async for ts_, ip, t, d in cur:
                evs.append({"ts": ts_human(ts_), "ip": ip, "type": t, "detail": d})
        return web.json_response({"events": evs})
    app.router.add_get("/status", status)
    app.router.add_get("/events", events)
    return app

async def main_loop():
    db = await init_db()
    bwmon = BandwidthMonitor()
    cache = {"bw": {}}
    app = await make_app(db, cache)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, *CONFIG["http_listen"])
    await site.start()
    while True:
        print(f"[{ts_human()}] Starting scan...")
        res = await discover_ips()
        for ip, up in res.items():
            await update_host_state(db, ip, up)
        await asyncio.sleep(CONFIG["bandwidth_check_interval"])
        bw = bwmon.sample()
        cache["bw"] = bw
        for nic, vals in bw.items():
            if max(vals["tx"], vals["rx"]) > CONFIG["bandwidth_threshold_bytes_s"]:
                telegram_send(f"[{CONFIG['hostname']}] High traffic on {nic}: {vals}")
        await asyncio.sleep(CONFIG["scan_interval"])

if __name__ == "__main__":
    try:
        asyncio.run(main_loop())
    except KeyboardInterrupt:
        print("Stopped.")
