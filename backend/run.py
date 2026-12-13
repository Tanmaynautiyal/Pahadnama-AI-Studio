"""Dev server entrypoint.

On Windows, uvicorn's default ProactorEventLoop is incompatible with psycopg
async connections — switch to the selector policy before uvicorn starts.

Usage: python run.py [--port 8000] [--reload]
"""
import asyncio
import sys

import uvicorn

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def main() -> None:
    port = 8000
    reload = "--reload" in sys.argv
    if "--port" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1])
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, reload=reload, proxy_headers=False)


if __name__ == "__main__":
    main()
