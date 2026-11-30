"""Supabase client bootstrap.

The anon key is public by design, but it still lives in .env so nobody has to
edit code to point the app at a different Supabase project.
"""

import os

from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv()


def create_supabase_client() -> Client | None:
    """Return a client, or None when .env has not been filled in yet."""
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        return None
    return create_client(url, key)


supabase: Client | None = create_supabase_client()
