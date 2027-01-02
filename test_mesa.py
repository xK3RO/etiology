import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import mesa

INDEX = """Package: mesa-vulkan-drivers
Version: 24.2.8-1
Depends: libc6 (>= 2.38), libllvm19, libexpat1 (>= 2.0.1)

Package: libllvm19
Version: 1:19.1.1
"""


LIBRARIES = "usr/lib/x86_64-linux-gnu"


class MesaTest(unittest.TestCase):
    def test_reads_an_index(self):
        packages = mesa.read_index(INDEX)
        self.assertEqual(list(packages), ["mesa-vulkan-drivers", "libllvm19"])
        self.assertEqual(packages["libllvm19"]["Version"], "1:19.1.1")

    def test_finds_the_llvm_that_mesa_needs(self):
        self.assertEqual(mesa.llvm_package(mesa.read_index(INDEX)[mesa.MESA]), "libllvm19")
        self.assertEqual(mesa.llvm_package({"Depends": "libllvm17t64, zlib1g"}), "libllvm17t64")
        self.assertIsNone(mesa.llvm_package({"Depends": "zlib1g"}))

    def test_reads_what_a_package_needs(self):
        package = {"Depends": "libc6 (>= 2.38), python3:any, libxml2 (>= 2.7.4), libtinfo6 | libtinfo5"}
        self.assertEqual(mesa.needed_packages(package), ["libc6", "python3", "libxml2", "libtinfo6"])
        self.assertEqual(mesa.needed_packages({}), [])

    def test_drivers_point_into_their_folder(self):
        for library in ["libvulkan_lvp.so", "/usr/lib/x86_64-linux-gnu/libvulkan_lvp.so"]:
            with tempfile.TemporaryDirectory() as folder:
                file = Path(folder) / "usr/share/vulkan/icd.d/lvp.json"
                file.parent.mkdir(parents=True)
                file.write_text(json.dumps({"ICD": {"library_path": library}}))
                mesa.point_to_folder(Path(folder), LIBRARIES)
                path = json.loads(file.read_text())["ICD"]["library_path"]
                self.assertEqual((file.parent / path).resolve(),
                                 (Path(folder) / LIBRARIES / "libvulkan_lvp.so").resolve())

    def test_opengl_comes_with_packages_of_the_same_version(self):
        packages = mesa.read_index("""Package: libglx-mesa0
Version: 25.0.7-1
Depends: libdrm2 (>= 2.4.121), mesa-libgallium (= 25.0.7-1)

Package: libegl-mesa0
Version: 25.0.7-1
Depends: libgbm1 (= 25.0.7-1), libother (= 3.0)

Package: libgl1-mesa-dri
Version: 25.0.7-1

Package: libgbm1
Version: 25.0.7-1
Depends: mesa-libgallium:amd64 (= 25.0.7-1)

Package: mesa-libgallium
Version: 25.0.7-1
""")
        self.assertEqual(mesa.opengl_packages(packages.get), packages)

    def test_guesses_the_package_of_a_library(self):
        names = ["libllvm20", "libxcb-dri2-0", "libelf1t64", "libdrm-radeon1"]
        missing = ["libdrm_radeon.so.1", "libelf.so.1", "libother.so.3"]
        self.assertEqual(mesa.likely_first(names, missing),
                         ["libelf1t64", "libdrm-radeon1", "libllvm20", "libxcb-dri2-0"])

    def test_short_driver_names(self):
        for path, name in [("/a/libvulkan_lvp.so", "lvp"), ("/a/libGLX_mesa.so.0.0.0", "GLX_mesa"),
                           ("/a/dri/radeonsi_dri.so", "radeonsi_dri")]:
            self.assertEqual(mesa.driver_name(path), name)

    def test_finds_every_update_between_two_dates(self):
        start = date(2026, 1, 1)
        changes = {0: "a", 1: "b", 40: "c", 41: "d", 199: "e"}

        def version_on(day):
            return changes[max(at for at in changes if at <= (day - start).days)]

        found = mesa.updates_between(start, start + timedelta(199), version_on)
        self.assertEqual({name: (day - start).days for name, day in found.items()},
                         {name: day for day, name in changes.items()})
        self.assertEqual(mesa.updates_between(start, start, version_on), {"a": start})


if __name__ == "__main__":
    unittest.main()
