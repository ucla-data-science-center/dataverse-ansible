#!/usr/bin/env python3
"""Render the homepage to a local file for preview: scripts/preview-homepage.py [output.html]"""
import pathlib
import sys

import jinja2
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent


def render():
    data = yaml.safe_load((ROOT / "files/homepage/features.yml").read_text())
    env = jinja2.Environment(trim_blocks=True, undefined=jinja2.StrictUndefined)
    return env.from_string((ROOT / "templates/custom-homepage.html.j2").read_text()).render(**data)


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/ucla-homepage.html")
    css = (ROOT / "files/branding/custom-stylesheet.css").read_text()
    out.write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1"><title>Homepage preview</title>'
        '<link rel="stylesheet" href="https://maxcdn.bootstrapcdn.com/bootstrap/3.4.1/css/bootstrap.min.css">'
        f"<style>{css}</style></head><body>{render()}</body></html>"
    )
    print(out)
