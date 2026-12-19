import os
import sys

import uvicorn

if getattr(sys, "frozen", False):
    sys.path.insert(0, os.path.dirname(sys.executable))

from server import app  # noqa: E402

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("SPOORBOUWER_PORT", "8001")), log_level="info", log_config=None)
