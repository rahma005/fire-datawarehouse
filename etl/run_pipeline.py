"""Rebuild the whole warehouse: python etl/run_pipeline.py"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = ["etl_fires.py", "enrich_dimensions.py", "build_summary_tables.py", "generate_docs.py"]

for step in STEPS:
    print(f"\n>>> {step}")
    subprocess.run([sys.executable, str(HERE / step)], check=True)
print("\nPipeline finished. Optional climate data: python etl/add_climate_data.py <csv>, "
      "then python etl/generate_docs.py")
