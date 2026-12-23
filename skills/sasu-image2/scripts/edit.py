#!/usr/bin/env python3
"""Reference-image edits through the saved, domain-specific roil provider."""
import argparse
import base64
import json
import os
from pathlib import Path
import ssl
from urllib.parse import urlsplit

import httpx
from openai import OpenAI, APIError


def load_key():
    # Only accept a generic skill key when its configured host is roil.
    key = os.environ.get("SASU_ROIL_API_KEY")
    if key:
        return key
    config_path = Path(__file__).resolve().parents[1] / "config.local.json"
    config = json.loads(config_path.read_text()) if config_path.exists() else {}
    base = os.environ.get("SASU_IMAGE2_BASE_URL") or config.get("base_url", "")
    url = urlsplit(base)
    if url.scheme != "https" or url.netloc != "api.roil.top" or url.path.rstrip("/") not in ("", "/v1") or url.query or url.fragment:
        raise RuntimeError("Set SASU_ROIL_API_KEY or configure an explicit https://api.roil.top/v1 provider")
    key = os.environ.get("SASU_IMAGE2_API_KEY") or config.get("api_key")
    if not key:
        raise RuntimeError("Missing domain-specific roil API key")
    return key


def make_client(key, transport=None):
    import certifi
    context = ssl.create_default_context(cafile=certifi.where())
    return OpenAI(
        api_key=key, base_url="https://api.roil.top/v1", max_retries=0,
        timeout=180,
        http_client=httpx.Client(
            verify=context, trust_env=False, follow_redirects=False, transport=transport,
        ),
    )


def edit(client, image, prompt):
    with Path(image).open("rb") as reference:
        return client.images.edit(
            model="gpt-image-2.6", image=reference, prompt=prompt,
            n=1, size="1024x1024", response_format="b64_json",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not args.image.is_file() or not args.image.stat().st_size:
        parser.error("A nonempty local reference image is required")
    if args.out.exists():
        parser.error("Output already exists")
    if args.dry_run:
        print(json.dumps({"base_url": "https://api.roil.top/v1", "model": "gpt-image-2.6", "image": str(args.image), "out": str(args.out), "network_requests": 0}))
        return 0
    with make_client(load_key()) as client:
        try:
            result = edit(client, args.image, args.prompt)
        except APIError as error:
            print(json.dumps({
                "error_type": type(error).__name__,
                "http_status": getattr(error, "status_code", None),
                "request_id": getattr(error, "request_id", None),
            }))
            return 1
    if not result.data or not result.data[0].b64_json:
        print(json.dumps({"error": "No inline image returned. URL downloads are disabled."}))
        return 1
    data = base64.b64decode(result.data[0].b64_json, validate=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("xb") as output:
        output.write(data)
    print(json.dumps({
        "ok": True, "bytes": len(data), "output": str(args.out),
        "request_id": getattr(result, "_request_id", None),
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
