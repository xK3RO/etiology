import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import processes


class ProcessesTest(unittest.TestCase):
    def setUp(self):
        processes.adopt_orphans()

    def test_stops_what_a_launcher_left_behind(self):
        # The first sleep moves to a session of its own, and the launcher ends right away.
        launcher = subprocess.Popen(["sh", "-c", "setsid sleep 60 & sleep 60 &"])
        launcher.wait()
        time.sleep(0.2)
        self.assertEqual(len(processes.started_by_us()), 2)
        processes.stop_all()
        self.assertEqual(processes.started_by_us(), [])

    def test_gives_a_program_time_to_close(self):
        with tempfile.TemporaryDirectory() as folder:
            saved = Path(folder) / "saved"
            text = f"trap 'sleep 0.3; touch {saved}; exit' TERM; while :; do sleep 0.05; done"
            program = subprocess.Popen(["bash", "-c", text])
            time.sleep(0.3)
            processes.stop_all()
            program.wait()
            self.assertTrue(saved.exists())

    def test_forces_a_program_that_refuses(self):
        text = "import signal, time; signal.signal(15, signal.SIG_IGN); print(flush=True); time.sleep(60)"
        program = subprocess.Popen([sys.executable, "-c", text], stdout=subprocess.PIPE)
        program.stdout.readline()
        processes.stop_all(patience=0.3)
        program.stdout.close()
        self.assertEqual(processes.started_by_us(), [])


if __name__ == "__main__":
    unittest.main()
