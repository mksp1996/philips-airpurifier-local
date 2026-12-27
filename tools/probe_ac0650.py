#!/usr/bin/env python3
"""Read-only CoAP probe to run on the purifier's own local network."""
import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "philips_airpurifier_local"))
from protocol import local_host, model_for  # noqa: E402


async def run(host: str) -> int:
    from philips_airctrl import CoAPClient

    responded = False
    for name in ("info", "status"):
        client = None
        try:
            async with asyncio.timeout(30):
                client = await CoAPClient.create(host=host, sync=name == "status")
                if name == "info":
                    result = await client.get_device_info()
                    print("CoAP device info: response received (raw details withheld)")
                else:
                    status, _ = await client.get_status(observe=False)
                    if not isinstance(status, dict):
                        raise ValueError("Invalid status format")
                    print("CoAP status: response received")
                    print("Model:", model_for(status))
                    print("Wi-Fi firmware:", status.get("WifiVersion", "not reported"))
                    print("Field names:", ", ".join(sorted(status.keys())))
                    responded = True
        except Exception as exc:
            print(f"CoAP {name}: no usable response ({type(exc).__name__})")
        finally:
            if client:
                try:
                    async with asyncio.timeout(5):
                        await client.shutdown()
                except Exception:
                    pass
    return 0 if responded else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", help="Private IPv4 address of your Philips purifier")
    args = parser.parse_args()
    try:
        host = local_host(args.host)
    except ValueError:
        parser.error("Use a private LAN IPv4 address")
    return asyncio.run(run(host))


if __name__ == "__main__":
    sys.exit(main())
