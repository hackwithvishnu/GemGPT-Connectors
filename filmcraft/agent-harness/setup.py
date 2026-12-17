#!/usr/bin/env python3
"""setup.py for cli-anything-filmcraft. Install with: pip install -e ."""
from setuptools import setup, find_namespace_packages

with open("cli_anything/filmcraft/README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="cli-anything-filmcraft",
    version="1.0.0",
    description="CLI-Anything harness for FilmCraft: edit video in the running FilmCraft app",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/hackwithvishnu/gemgpt-connectors",
    packages=find_namespace_packages(include=["cli_anything.*"]),
    package_data={"cli_anything.filmcraft": ["skills/*.md"]},
    python_requires=">=3.10",
    install_requires=["click>=8.0.0", "prompt-toolkit>=3.0.0"],
    extras_require={"test": ["pytest>=7"]},
    entry_points={"console_scripts": ["cli-anything-filmcraft=cli_anything.filmcraft.filmcraft_cli:main"]},
    license="Apache-2.0",
)
