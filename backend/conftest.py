import sys
from pathlib import Path

# Add backend/ to sys.path so `from app.main import app` resolves
# whether pytest is run from backend/ or from the repo root.
sys.path.insert(0, str(Path(__file__).parent))
