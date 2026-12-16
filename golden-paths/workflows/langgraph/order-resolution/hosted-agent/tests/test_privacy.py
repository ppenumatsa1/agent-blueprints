import os
from pathlib import Path
import subprocess
import sys
import unittest


class PrivacyTest(unittest.TestCase):
    def test_real_sdk_logging_and_exported_spans(self):
        env = os.environ.copy()
        env.pop("OTEL_SDK_DISABLED", None)
        process = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("privacy_probe.py"))],
            env=env, text=True, capture_output=True, timeout=60,
        )
        self.assertEqual(process.returncode, 0, process.stderr[-4000:])
        self.assertIn("PRIVACY_PROBE_PASSED", process.stdout)


if __name__ == "__main__":
    unittest.main()
