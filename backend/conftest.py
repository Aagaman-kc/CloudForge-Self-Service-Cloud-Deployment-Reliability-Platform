import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

'''
Why this file exists: When you run pytest from backend/, Python needs to find app.main. This one line guarantees backend/ is on the import path, no matter how you invoke pytest. One less "ModuleNotFoundError" debugging session.
'''