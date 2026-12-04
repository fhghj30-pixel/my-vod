name: Convert Fantaiying to M3U8

on:
  push:
    branches:
      - main
  schedule:
    - cron: '0 2,14 * * *'
  workflow_dispatch:

permissions:
  contents: write

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install requests
      - run: python fantaiying_to_m3u.py
      - name: Push M3U8 file
        run: |
          git config --local user.email "github-actions[bot]@users.noreply.github.com"
          git config --local user.name "github-actions[bot]"
          git add vod_playlist.m3u8
          git diff --quiet && git diff --staged --quiet || (git commit -m "update vod m3u8 playlist" && git push)
