import time
from sqlalchemy import inspect
from .database import engine
from . import models  # Register ORM metadata before worker starts.
from .dispatch import run_worker

if __name__ == "__main__":
    # The API process creates the schema. Wait for it instead of racing CREATE TABLE.
    for _ in range(60):
        try:
            if inspect(engine).has_table("device_commands"):
                break
        except Exception:
            pass
        time.sleep(1)
    else:
        raise RuntimeError("JUICED database schema was not initialized by the API service")
    run_worker()
