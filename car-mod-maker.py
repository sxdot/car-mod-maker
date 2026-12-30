#!/usr/bin/env python3
"""Start Car Mod Maker: python3 car-mod-maker.py"""
import sys

if sys.version_info < (3, 11):
    sys.exit('Car Mod Maker needs Python 3.11 or newer.')
from carmaker.__main__ import main

if __name__ == '__main__':
    main()
