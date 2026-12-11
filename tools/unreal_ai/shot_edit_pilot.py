"""Run one local CPU-only edit exercise and emit a machine-readable receipt."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import time
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path, help="Local instruction-tuned GGUF model")
    parser.add_argument("--server", default="forge-llama-server")
    args = parser.parse_args()
    model = args.model.resolve(strict=True)
    available_kib = int(next(line for line in Path("/proc/meminfo").read_text().splitlines()
                             if line.startswith("MemAvailable:")).split()[1])
    if available_kib * 1024 - model.stat().st_size < 17 * 1024**3:
        raise SystemExit("Insufficient free system RAM for the model and workstation reserve")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    token = secrets.token_urlsafe(24)
    command = ["nice", "-n", "15", args.server, "-m", str(model), "--host", "127.0.0.1",
               "--port", str(port), "--device", "none", "-ngl", "0", "--no-op-offload",
               "--no-kv-offload", "--no-warmup", "--reasoning", "off", "-c", "1024",
               "-t", "2", "-tb", "2", "-np", "1", "--alias", "shot-editor"]
    server_env = dict(os.environ, CUDA_VISIBLE_DEVICES="", LLAMA_API_KEY=token)
    start = time.monotonic()
    server = subprocess.Popen(command, env=server_env, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL)

    def call(path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = Request(f"http://127.0.0.1:{port}/{path}", data=data,
                          headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
        with urlopen(request, timeout=90) as response:
            return json.load(response)

    try:
        while time.monotonic() - start < 60 and server.poll() is None:
            try:
                if call("health").get("status") == "ok":
                    break
            except OSError:
                pass
            time.sleep(0.2)
        else:
            raise RuntimeError("CPU server failed to initialize")
        shot = {"sequence": "/Game/Sequences/ExistingCorridorShot", "start": 0, "end": 48}
        schema = {"type": "object", "properties": {"sequence": {"type": "string"},
                  "start": {"type": "integer"}, "end": {"type": "integer"}},
                  "required": list(shot), "additionalProperties": False}
        prompt = ("This is an Unreal shot at 24 fps. Shorten its end by 12 frames. "
                  "Preserve its other fields. Return only JSON. Input: " + json.dumps(shot))
        warm = time.monotonic()
        result = call("v1/chat/completions", {"model": "shot-editor", "temperature": 0,
                      "seed": 42, "max_tokens": 96, "messages": [{"role": "user", "content": prompt}],
                      "response_format": {"type": "json_schema", "json_schema": {
                          "name": "shot", "strict": True, "schema": schema}}})
        proposed = json.loads(result["choices"][0]["message"]["content"])
        expected = dict(shot, end=36)
        if proposed != expected or any(type(proposed[k]) != int for k in ("start", "end")):
            raise RuntimeError("Proposed edit failed semantic validation: " + json.dumps(proposed))
        print(json.dumps({"measured_utc": datetime.now(timezone.utc).isoformat(),
                          "model_file": model.name, "device": "CPU", "threads": 2,
                          "source": shot, "edit": proposed, "display_rate": 24,
                          "startup_seconds": round(warm - start, 3),
                          "request_seconds": round(time.monotonic() - warm, 3),
                          "usage": result.get("usage"), "status": "validated_proposal"}, indent=2))
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()


if __name__ == "__main__":
    main()
