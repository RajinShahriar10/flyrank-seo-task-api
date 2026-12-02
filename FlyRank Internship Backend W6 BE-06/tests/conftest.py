import os

# The SDK refuses to serve without a signing key unless dev mode is on.
os.environ.setdefault("INNGEST_DEV", "1")
