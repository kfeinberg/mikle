#!/bin/sh
# Download the MTA subway GTFS feed into raw/gtfs.
set -eu
cd "$(dirname "$0")/.."
mkdir -p raw/gtfs
curl -fsSL -o raw/gtfs_subway.zip https://rrgtfsfeeds.s3.amazonaws.com/gtfs_subway.zip
unzip -o -q raw/gtfs_subway.zip -d raw/gtfs
echo "GTFS feed in raw/gtfs"
