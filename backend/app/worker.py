from .database import Base, engine
from . import models  # Register ORM metadata before worker starts.
from .dispatch import run_worker

Base.metadata.create_all(bind=engine)

if __name__ == "__main__":
    run_worker()
