from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from radar import RadarFrame, decode_radar_file
from tracking import StormUpdate, parse_konrad3d_xml


_BERLIN = ZoneInfo("Europe/Berlin")
HISTORICAL_START = datetime(2025, 5, 28, 17, 30, tzinfo=_BERLIN).astimezone(
    timezone.utc
)
HISTORICAL_END = datetime(2025, 5, 29, 0, 0, tzinfo=_BERLIN).astimezone(
    timezone.utc
)
HISTORICAL_SCAN_DWELL_SECONDS = 120
HISTORICAL_RADAR_DIRECTORY = Path.home() / "Downloads" / "28may"
HISTORICAL_KONRAD3D_DIRECTORY = (
    Path.home() / "Downloads" / "StormChase_2025-05-28" / "konrad3d"
)

_RADAR_FILENAME = re.compile(r"-(\d{6})(\d{4})-dwd---bin$")
_KONRAD3D_FILENAME = re.compile(r"^KONRAD3D_(\d{8})T(\d{6})\.xml$")


@dataclass(frozen=True)
class HistoricalScan:
    timestamp: datetime
    radar_path: Path
    konrad3d_path: Path


@dataclass(frozen=True)
class HistoricalSnapshot:
    timestamp: datetime
    radar_frame: RadarFrame
    storm_update: StormUpdate


def _timestamp_from_radar_name(path: Path) -> datetime | None:
    match = _RADAR_FILENAME.search(path.name)
    if match is None:
        return None
    return datetime.strptime(
        "".join(match.groups()),
        "%y%m%d%H%M",
    ).replace(tzinfo=timezone.utc)


def _timestamp_from_konrad3d_name(path: Path) -> datetime | None:
    match = _KONRAD3D_FILENAME.fullmatch(path.name)
    if match is None:
        return None
    return datetime.strptime(
        "".join(match.groups()),
        "%Y%m%d%H%M%S",
    ).replace(tzinfo=timezone.utc)


def discover_historical_scans(
    radar_directory: Path = HISTORICAL_RADAR_DIRECTORY,
    konrad3d_directory: Path = HISTORICAL_KONRAD3D_DIRECTORY,
) -> tuple[HistoricalScan, ...]:
    if not radar_directory.is_dir():
        raise FileNotFoundError(f"Historical reflectivity directory not found: {radar_directory}")
    if not konrad3d_directory.is_dir():
        raise FileNotFoundError(f"Historical KONRAD3D directory not found: {konrad3d_directory}")

    radar_files = {
        timestamp: path
        for path in radar_directory.iterdir()
        if path.is_file()
        and (timestamp := _timestamp_from_radar_name(path)) is not None
    }
    konrad3d_files = {
        timestamp: path
        for path in konrad3d_directory.iterdir()
        if path.is_file()
        and (timestamp := _timestamp_from_konrad3d_name(path)) is not None
    }
    if not radar_files:
        raise FileNotFoundError(
            f"No timestamped DWD reflectivity files found in {radar_directory}"
        )
    if not konrad3d_files:
        raise FileNotFoundError(
            f"No timestamped KONRAD3D files found in {konrad3d_directory}"
        )

    scans = tuple(
        HistoricalScan(timestamp, radar_files[timestamp], konrad3d_files[timestamp])
        for timestamp in sorted(radar_files.keys() & konrad3d_files.keys())
        if HISTORICAL_START <= timestamp < HISTORICAL_END
    )
    if not scans:
        raise ValueError(
            "No matching reflectivity and KONRAD3D scans were found between "
            "May 28, 2025 17:30 and midnight Europe/Berlin."
        )
    return scans


def load_historical_scan(scan: HistoricalScan) -> HistoricalSnapshot:
    radar_frame = decode_radar_file(
        scan.radar_path.read_bytes(),
        timestamp=scan.timestamp,
    )
    storm_update = parse_konrad3d_xml(scan.konrad3d_path.read_bytes())
    return HistoricalSnapshot(
        timestamp=scan.timestamp,
        radar_frame=radar_frame,
        storm_update=StormUpdate(
            cells=storm_update.cells,
            timestamp=scan.timestamp,
        ),
    )
