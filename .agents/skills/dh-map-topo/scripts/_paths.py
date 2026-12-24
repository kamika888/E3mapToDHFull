"""Shared paths for the dh-map-topo skill.

Working data lives in ../data (gitignored). Runtime helper caches can be
rebuilt with prepare_data.py from data/backup originals and ETOPO1.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
DATA = os.path.join(SKILL, 'data')
OUT = DATA
REF = os.path.join(DATA, 'ref')
BACKUP = os.path.join(DATA, 'backup')
VARIANTS = os.path.join(DATA, 'variants')
sys.path.insert(0, HERE)
