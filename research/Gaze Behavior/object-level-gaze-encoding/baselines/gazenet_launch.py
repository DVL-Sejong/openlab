"""Runs in the environment of gazeNet: calls run_gazeNet.py of the repository with the remaining arguments.

    python gazenet_launch.py <gazeNet repository> <root> <dataset> --save_pred --num_workers 0
"""
import importlib, os, runpy, sys

repo = os.path.abspath(sys.argv[1])
sys.path.insert(0, repo)
for name in ('utils', 'etdata', 'data_loader'):
    sys.modules[name] = importlib.import_module(f'utils_lib.{name}')
os.chdir(repo)
sys.argv = ['run_gazeNet.py'] + sys.argv[2:]
runpy.run_path('run_gazeNet.py', run_name='__main__')
