import sys
import os

# Troque 'seuusuario' pelo seu username do PythonAnywhere
project_path = '/home/seuusuario/pokedex_tcg'
if project_path not in sys.path:
    sys.path.insert(0, project_path)

from app import app as application
