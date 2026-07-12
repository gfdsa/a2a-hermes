#!/usr/bin/env python3
"""Run one real Hermes A2A adapter with a deterministic minimal handler."""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import logging
import os
import signal
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
HERMES_SOURCE = ROOT / "vendor" / "hermes-agent-benny"


def load_plugin(plugin_dir: Path):
    package_name = "demo_a2a_plugin"
    spec = importlib.util.spec_from_file_location(
        package_name,
        plugin_dir / "__init__.py",
        submodule_search_locations=[str(plugin_dir)],
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load plugin from {plugin_dir}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[package_name] = module
    spec.loader.exec_module(module)
    return module


async def main(args: argparse.Namespace) -> None:
    home = Path(args.home).resolve()
    home.mkdir(parents=True, exist_ok=True)
    os.environ.update({
        "HERMES_HOME": str(home),
        "A2A_PORT": str(args.port),
        "A2A_AGENT_NAME": args.name,
        "A2A_AGENT_DESCRIPTION": f"Minimal deterministic Hermes instance ({args.variant})",
        "A2A_REPLY_TIMEOUT": "10",
        "A2A_ALLOW_ALL_USERS": "true",
        "HERMES_HUMAN_DELAY_MODE": "off",
    })
    sys.path.insert(0, str(HERMES_SOURCE))

    from gateway.config import PlatformConfig

    plugin = load_plugin(Path(args.plugin_dir).resolve())
    adapter_module = sys.modules[f"{plugin.__name__}.adapter"] if f"{plugin.__name__}.adapter" in sys.modules else None
    if adapter_module is None:
        from importlib import import_module
        adapter_module = import_module(f"{plugin.__name__}.adapter")

    config = PlatformConfig(
        enabled=True,
        typing_indicator=False,
        extra={"enabled": True, "advertised_toolsets": ["demo"]},
    )
    adapter = adapter_module.A2AAdapter(config)

    async def deterministic_handler(event) -> str:
        logging.info("received task %s", event.message_id)
        return "SDK_REPRO_OK"

    adapter.set_message_handler(deterministic_handler)
    if not await adapter.connect():
        raise RuntimeError(f"failed to start {args.variant} adapter on port {args.port}")

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signum, stop.set)

    logging.info(
        "%s Hermes A2A instance ready at http://127.0.0.1:%d (plugin=%s)",
        args.variant,
        args.port,
        Path(args.plugin_dir).resolve(),
    )
    try:
        await stop.wait()
    finally:
        await adapter.disconnect()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant", required=True, choices=("unmodified", "modified"))
    parser.add_argument("--plugin-dir", required=True)
    parser.add_argument("--home", required=True)
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--name", required=True)
    return parser.parse_args()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(main(parse_args()))
