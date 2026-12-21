"""Local TCP forwarder: 127.0.0.1:14002 -> IB Gateway on Legion (100.116.58.45:4002)
via the runtime Tailscale proxy (HTTP CONNECT on port 3130).
Lets ordinary socket clients (ib_async) reach the tailnet-only Gateway.
Run in background:  python3 ib_fwd.py
"""
import asyncio, base64, os, re, sys

TARGET = ("100.116.58.45", 4002)
LISTEN = ("127.0.0.1", 14002)

def proxy_cfg():
    hp = os.environ.get("HTTPS_PROXY", "")
    m = re.match(r"https?://([^:]+):([^@]+)@([^:/]+):(\d+)", hp)
    if not m:
        sys.exit("HTTPS_PROXY not in expected form")
    auth = base64.b64encode(f"{m.group(1)}:{m.group(2)}".encode()).decode()
    return m.group(3), 3130, auth

async def pipe(r, w):
    try:
        while True:
            d = await r.read(65536)
            if not d:
                break
            w.write(d)
            await w.drain()
    except Exception:
        pass
    finally:
        try:
            w.close()
        except Exception:
            pass

async def handle(cr, cw):
    host, port, auth = proxy_cfg()
    try:
        pr, pw = await asyncio.open_connection(host, port)
        th, tp = TARGET
        pw.write((f"CONNECT {th}:{tp} HTTP/1.1\r\nHost: {th}:{tp}\r\n"
                  f"Proxy-Authorization: Basic {auth}\r\n"
                  f"Proxy-Connection: Keep-Alive\r\n\r\n").encode())
        await pw.drain()
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = await pr.read(4096)
            if not chunk:
                cw.close(); return
            buf += chunk
        if b" 200 " not in buf.split(b"\r\n")[0]:
            print("CONNECT refused:", buf.split(b"\r\n")[0], flush=True)
            cw.close(); return
        print("tunnel up", flush=True)
        await asyncio.gather(pipe(cr, pw), pipe(pr, cw))
    except Exception as e:
        print("fwd error:", e, flush=True)
        try: cw.close()
        except Exception: pass

async def main():
    srv = await asyncio.start_server(handle, *LISTEN)
    print(f"listening on {LISTEN} -> {TARGET}", flush=True)
    async with srv:
        await srv.serve_forever()

if __name__ == "__main__":
    asyncio.run(main())
