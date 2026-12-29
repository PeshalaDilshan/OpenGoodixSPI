import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.diagnostics.device import (
    LEGACY_DEVICE,
    resolve_device,
)


class DeviceResolutionTests(unittest.TestCase):
    @patch("tools.diagnostics.device.glob.glob")
    @patch("tools.diagnostics.device.os.path.exists")
    def test_explicit_device_is_preserved(self, exists, glob):
        self.assertEqual(resolve_device("/dev/custom-fingerprint"), "/dev/custom-fingerprint")
        exists.assert_not_called()
        glob.assert_not_called()

    @patch("tools.diagnostics.device.glob.glob", return_value=[])
    @patch("tools.diagnostics.device.os.path.exists")
    def test_legacy_node_is_preferred(self, exists, _glob):
        exists.side_effect = lambda path: path == LEGACY_DEVICE
        self.assertEqual(resolve_device(), LEGACY_DEVICE)

    @patch("tools.diagnostics.device.glob.glob", return_value=[
        "/dev/opengoodixspi-spi2.0"
    ])
    @patch("tools.diagnostics.device.os.path.exists")
    def test_discovers_single_instance(self, exists, _glob):
        exists.side_effect = lambda path: path == "/dev/opengoodixspi-spi2.0"
        self.assertEqual(resolve_device(), "/dev/opengoodixspi-spi2.0")

    @patch("tools.diagnostics.device.glob.glob", return_value=[
        "/dev/opengoodixspi-spi2.0",
        "/dev/opengoodixspi-spi3.0",
    ])
    @patch("tools.diagnostics.device.os.path.exists")
    def test_requires_explicit_selection_for_multiple_instances(self, exists, _glob):
        exists.side_effect = lambda path: path in {
            "/dev/opengoodixspi-spi2.0",
            "/dev/opengoodixspi-spi3.0",
        }
        with self.assertRaisesRegex(RuntimeError, "Multiple OpenGoodixSPI instances"):
            resolve_device()

    @patch("tools.diagnostics.device.glob.glob", return_value=[])
    @patch("tools.diagnostics.device.os.path.exists", return_value=False)
    def test_reports_when_no_instance_exists(self, _exists, _glob):
        with self.assertRaisesRegex(FileNotFoundError, "No OpenGoodixSPI device"):
            resolve_device()


if __name__ == "__main__":
    unittest.main()
