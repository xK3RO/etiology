import tempfile
import unittest
from pathlib import Path

import launch


class LaunchTest(unittest.TestCase):
    def run_shell(self, text, seconds=5):
        return self.run_and_watch(text, seconds).code

    def run_and_watch(self, text, seconds=5):
        """Run a shell line with a made-up Mesa folder that has one driver."""
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "usr/share/vulkan/icd.d/lvp.json"
            file.parent.mkdir(parents=True)
            file.touch()
            return launch.launch(["sh", "-c", text], folder, seconds)

    def test_how_a_program_ends(self):
        for text, ending in [
            ("true", ("finished", True)),
            ("exit 3", ("stopped with exit code 3", False)),
            ("kill -SEGV $$", ("crashed (SIGSEGV)", False)),
            ("sh -c 'kill -ABRT $$'; exit $?", ("crashed (SIGABRT)", False)),
        ]:
            self.assertEqual(launch.judge(self.run_and_watch(text)), ending, text)

    def test_running_too_long(self):
        busy = self.run_and_watch("while :; do :; done", seconds=0.5)
        self.assertEqual(launch.judge(busy), ("still running", True))
        self.assertEqual(launch.judge(busy, must_exit=True), ("hung", False))

    def test_doing_nothing_is_frozen(self):
        idle = self.run_and_watch("sleep 30", seconds=0.5)
        self.assertEqual(launch.judge(idle)[1], False)
        self.assertEqual(launch.judge(idle, may_idle=True), ("still running", True))

    def test_a_game_that_outlives_its_launcher(self):
        self.assertEqual(self.run_shell("setsid sleep 30 &", seconds=0.5), None)
        self.assertEqual(self.run_shell("sleep 0.3 &"), 0)
        self.assertEqual(self.run_shell("sleep 30 & exit 3"), 3)

    def test_the_program_gets_the_chosen_driver(self):
        self.assertEqual(self.run_shell('test -f "$VK_DRIVER_FILES"'), 0)
        self.assertEqual(self.run_shell('test -z "$(ls "$MESA_SHADER_CACHE_DIR")"'), 0)

    def test_a_driver_from_elsewhere_does_not_count(self):
        ours, system = "/m/25.0/usr/lib/libvulkan_lvp.so", "/usr/lib/libvulkan_lvp.so"
        self.assertTrue(launch.used_only("/m/25.0", {ours}))
        self.assertFalse(launch.used_only("/m/25.0", {ours, system}))
        self.assertFalse(launch.used_only("/m/25.0", set()))

    def test_opengl_only_counts_when_the_version_has_it(self):
        with tempfile.TemporaryDirectory() as folder:
            libraries = Path(folder).resolve() / "usr/lib/x86_64-linux-gnu"
            ours, system = f"{libraries}/libvulkan_lvp.so", "/usr/lib/libgallium-25.2.8.so"
            self.assertTrue(launch.used_only(folder, {ours, system}))
            self.assertFalse(launch.used_only(folder, {system}))
            self.assertTrue(launch.needs_opengl(folder, {system, "/usr/lib/dri/swrast_dri.so"}))
            self.assertFalse(launch.needs_opengl(folder, {ours, system}))
            (libraries / "dri").mkdir(parents=True)
            self.assertFalse(launch.used_only(folder, {ours, system}))
            self.assertTrue(launch.used_only(folder, {f"{libraries}/libgallium-25.0.7.so"}))
            self.assertFalse(launch.needs_opengl(folder, {system}))


if __name__ == "__main__":
    unittest.main()
