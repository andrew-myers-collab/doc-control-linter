"""Write the synthetic sample set. Usage: python scripts/make_sample_data.py [OUT_DIR]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dclint.sampledata import generate, generate_extended  # noqa: E402

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent.parent / "sample_data")
    generate_extended(out)
    print(f"Wrote {generate(out)} documents to {out}")
