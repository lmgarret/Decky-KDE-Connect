"""Tiny stand-in for kdeconnect_deck.helper, speaking the JSON-lines protocol.

Usage: python fake_helper.py MODE
  echo:   answers every request with {"id", "ok": true, "result": {"op", "args"}}.
          Op "emit" first sends the event {"event": args["event"], "data": args["data"]}.
          Op "fail" answers {"id", "ok": false, "error": "boom"}.
  silent: reads requests and never answers.
  crash:  writes one stderr line and exits with status 1.
"""

import json
import sys


def send(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "echo"
    sys.stderr.write(f"fake helper started in {mode} mode\n")
    sys.stderr.flush()
    if mode == "crash":
        sys.exit(1)
    for line in sys.stdin:
        if mode == "silent":
            continue
        req = json.loads(line)
        op, args = req.get("op"), req.get("args", {})
        if op == "emit":
            send({"event": args["event"], "data": args.get("data")})
        if op == "fail":
            send({"id": req["id"], "ok": False, "error": "boom"})
        else:
            send({"id": req["id"], "ok": True, "result": {"op": op, "args": args}})


if __name__ == "__main__":
    main()
