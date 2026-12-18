import os
import uvicorn
from .app import create_app


def main():
    app = create_app()
    uvicorn.run(app, host=os.getenv("PACKSPHERE_HOST", "127.0.0.1"), port=int(os.getenv("PACKSPHERE_PORT", "8000")))


if __name__ == "__main__":
    main()
