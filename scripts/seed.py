"""KenHut OS - Seeder (delegates to full seeder)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.seed_full import run
if __name__ == "__main__":
    run()
