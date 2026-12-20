& ./venv/Scripts/Activate.ps1
pip install -r requirements.txt
pytest --benchmark-autosave --benchmark-sort=mean
