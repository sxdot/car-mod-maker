"""Run the isolated V0.3 review build; no production settings are changed."""
import os
from pathlib import Path
root = Path(__file__).resolve().parent
os.environ['CARMAKER_CONFIG'] = str(root / 'preview-config')
from carmaker import settings
if not (settings.folder() / 'settings.json').exists():
    settings.save({'projects': str(root / 'preview-projects')})
from carmaker.__main__ import main
main()
