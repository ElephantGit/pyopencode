#!/usr/bin/env python3
"""
AI Coder - Quick start script
"""
import sys
import os

# Add the project to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'ai_coder'))

from ai_coder.cli.main import main

if __name__ == "__main__":
    main()
