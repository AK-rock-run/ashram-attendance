"""Starts the backend without fastapi.exe (which Windows may block).
Run from the project root:   python run_backend.py
If it fails because of reload:   python run_backend.py noreload
"""
import sys

import uvicorn

if __name__ == "__main__":
    reload = "noreload" not in sys.argv
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=reload)