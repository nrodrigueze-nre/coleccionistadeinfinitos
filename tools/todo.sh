#!/bin/sh
# Recalcula todo después de agregar o cambiar una lista o un año de Billboard
cd "$(dirname "$0")/.." && python3 tools/build_billboard.py && python3 tools/build_aclamados.py | tail -5 && python3 tools/build_stats.py && python3 tools/build_menu.py && python3 tools/build_search.py && python3 tools/build_facts.py && python3 tools/build_widget.py && cp index.html Index.html
