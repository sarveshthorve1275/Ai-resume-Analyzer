from db import engine
import traceback

try:
    with engine.connect() as conn:
        print("✅ Connected successfully!")
except Exception as e:
    print(type(e))
    print(repr(e))
    traceback.print_exc()