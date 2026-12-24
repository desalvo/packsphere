"""Initialize a new PackSphere Compose project without displaying credentials."""

import argparse
import os
import secrets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        fd = os.open(".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        parser.error(".env already exists. Keep the existing credentials or rotate them explicitly.")
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        # Hex keeps the password safe to interpolate in a PostgreSQL connection URL.
        stream.write(f"POSTGRES_PASSWORD={secrets.token_hex(32)}\n")
        stream.write(f"PACKSPHERE_JWT_SECRET={secrets.token_hex(48)}\n")
        stream.write("PACKSPHERE_BOOTSTRAP_USER=admin\n")
        stream.write(f"PACKSPHERE_BOOTSTRAP_PASSWORD={secrets.token_hex(32)}\n")


if __name__ == "__main__":
    main()
