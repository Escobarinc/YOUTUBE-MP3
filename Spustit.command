#!/bin/bash
cd "$(dirname "$0")"
open "http://localhost:8500"
python3 app.py
