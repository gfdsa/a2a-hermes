#!/usr/bin/env python3
"""Exercise two Hermes A2A plugin deployments with the official Python SDK."""

from __future__ import annotations

import argparse
import asyncio
import sys
from dataclasses import dataclass
from uuid import uuid4

import httpx
from google.protobuf.json_format import MessageToDict

from a2a.client import ClientConfig, ClientFactory
from a2a.types.a2a_pb2 import Message, Part, Role, SendMessageRequest


@dataclass(frozen=True)
class CheckResult:
    deployment: str
    operation: str
    passed: bool
    detail: str


def request(message: str) -> SendMessageRequest:
    return SendMessageRequest(
        message=Message(
            message_id=str(uuid4()),
            role=Role.ROLE_USER,
            parts=[Part(text=message, media_type="text/plain")],
        )
    )


async def check(
    deployment: str,
    base_url: str,
    operation: str,
    message: str,
    token: str | None,
    timeout: float,
) -> CheckResult:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    streaming = operation == "stream"
    try:
        async with httpx.AsyncClient(headers=headers, timeout=timeout) as http:
            factory = ClientFactory(
                ClientConfig(streaming=streaming, httpx_client=http)
            )
            client = await factory.create_from_url(base_url.rstrip("/"))
            events = [
                MessageToDict(event, preserving_proto_field_name=False)
                async for event in client.send_message(request(message))
            ]
        return CheckResult(deployment, operation, True, repr(events))
    except Exception as exc:  # the SDK exception is the reproduction output
        detail = f"{type(exc).__name__}: {exc}"
        return CheckResult(deployment, operation, False, detail)


async def run(args: argparse.Namespace) -> int:
    specs = (
        ("unmodified", args.unmodified_url, args.unmodified_token),
        ("modified", args.modified_url, args.modified_token),
    )
    results = await asyncio.gather(
        *(
            check(name, url, operation, args.message, token, args.timeout)
            for name, url, token in specs
            for operation in ("send", "stream")
        )
    )

    print(f"a2a-sdk reproduction against message: {args.message!r}\n")
    for result in results:
        mark = "PASS" if result.passed else "FAIL"
        print(f"[{mark}] {result.deployment:10} {result.operation:6} {result.detail}")

    by_key = {(r.deployment, r.operation): r for r in results}
    expected = all(
        not by_key[("unmodified", operation)].passed
        and by_key[("modified", operation)].passed
        for operation in ("send", "stream")
    )
    if expected:
        print("\nReproduced: unmodified fails both SDK paths; modified passes both.")
        return 0

    print("\nUnexpected result: expected unmodified=FAIL and modified=PASS.", file=sys.stderr)
    return 1


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare unmodified and patched Hermes A2A plugins using a2a-sdk 1.1.0."
    )
    parser.add_argument("--unmodified-url", required=True)
    parser.add_argument("--modified-url", required=True)
    parser.add_argument("--unmodified-token")
    parser.add_argument("--modified-token")
    parser.add_argument("--message", default="Reply with exactly: SDK_REPRO_OK")
    parser.add_argument("--timeout", type=float, default=300.0)
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run(parse_args())))
