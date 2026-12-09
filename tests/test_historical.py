from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from historical import (
    HISTORICAL_END,
    HISTORICAL_START,
    HistoricalScan,
    discover_historical_scans,
    load_historical_scan,
)
from tracking import StormUpdate


class HistoricalScanDiscoveryTests(unittest.TestCase):
    def test_pairs_scans_in_the_requested_local_day_window(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            radar_directory = root / "radar"
            konrad3d_directory = root / "konrad3d"
            radar_directory.mkdir()
            konrad3d_directory.mkdir()

            timestamps = (
                datetime(2025, 5, 28, 15, 25, tzinfo=timezone.utc),
                HISTORICAL_START,
                datetime(2025, 5, 28, 15, 35, tzinfo=timezone.utc),
                HISTORICAL_END,
            )
            for timestamp in timestamps:
                date_and_time = timestamp.strftime("%y%m%d%H%M")
                radar_name = (
                    f"raa01-yw2017.002_10000-{date_and_time}-dwd---bin"
                )
                xml_name = (
                    f"KONRAD3D_{timestamp.strftime('%Y%m%dT%H%M%S')}.xml"
                )
                (radar_directory / radar_name).touch()
                (konrad3d_directory / xml_name).touch()

            scans = discover_historical_scans(radar_directory, konrad3d_directory)

        self.assertEqual(
            tuple(scan.timestamp for scan in scans),
            (
                HISTORICAL_START,
                datetime(2025, 5, 28, 15, 35, tzinfo=timezone.utc),
            ),
        )

    def test_rejects_archive_without_matching_products(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            radar_directory = root / "radar"
            konrad3d_directory = root / "konrad3d"
            radar_directory.mkdir()
            konrad3d_directory.mkdir()
            (radar_directory / "raa01-yw2017.002_10000-2505281530-dwd---bin").touch()
            (konrad3d_directory / "KONRAD3D_20250528T153500.xml").touch()

            with self.assertRaisesRegex(ValueError, "No matching"):
                discover_historical_scans(radar_directory, konrad3d_directory)


class HistoricalScanLoadingTests(unittest.TestCase):
    def test_loads_both_products_at_the_scan_timestamp(self) -> None:
        timestamp = HISTORICAL_START
        with TemporaryDirectory() as temporary_directory:
            radar_path = Path(temporary_directory) / "radar.bin"
            konrad3d_path = Path(temporary_directory) / "tracking.xml"
            radar_path.write_bytes(b"radar")
            konrad3d_path.write_bytes(b"tracking")
            scan = HistoricalScan(timestamp, radar_path, konrad3d_path)
            parsed_update = StormUpdate(cells=(), timestamp=None)

            with (
                patch("historical.decode_radar_file", return_value="frame") as decode,
                patch(
                    "historical.parse_konrad3d_xml",
                    return_value=parsed_update,
                ) as parse,
            ):
                snapshot = load_historical_scan(scan)

        decode.assert_called_once_with(b"radar", timestamp=timestamp)
        parse.assert_called_once_with(b"tracking")
        self.assertEqual(snapshot.timestamp, timestamp)
        self.assertIs(snapshot.radar_frame, "frame")
        self.assertEqual(snapshot.storm_update.timestamp, timestamp)


if __name__ == "__main__":
    unittest.main()
