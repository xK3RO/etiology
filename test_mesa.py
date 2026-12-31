import json
import tempfile
import unittest
from pathlib import Path

import mesa

INDEX = """Package: mesa-vulkan-drivers
Version: 24.2.8-1
Depends: libc6 (>= 2.38), libllvm19, libexpat1 (>= 2.0.1)

Package: libllvm19
Version: 1:19.1.1
"""


class MesaTest(unittest.TestCase):
    def test_reads_an_index(self):
        packages = mesa.read_index(INDEX)
        self.assertEqual(list(packages), ["mesa-vulkan-drivers", "libllvm19"])
        self.assertEqual(packages["libllvm19"]["Version"], "1:19.1.1")

    def test_finds_the_llvm_that_mesa_needs(self):
        self.assertEqual(mesa.llvm_package(mesa.read_index(INDEX)[mesa.MESA]), "libllvm19")
        self.assertEqual(mesa.llvm_package({"Depends": "libllvm17t64, zlib1g"}), "libllvm17t64")
        self.assertIsNone(mesa.llvm_package({"Depends": "zlib1g"}))

    def test_drivers_point_into_their_folder(self):
        for library in ["libvulkan_lvp.so", "/usr/lib/x86_64-linux-gnu/libvulkan_lvp.so"]:
            with tempfile.TemporaryDirectory() as folder:
                file = Path(folder) / "usr/share/vulkan/icd.d/lvp.json"
                file.parent.mkdir(parents=True)
                file.write_text(json.dumps({"ICD": {"library_path": library}}))
                mesa.point_to_folder(Path(folder))
                path = json.loads(file.read_text())["ICD"]["library_path"]
                self.assertEqual((file.parent / path).resolve(),
                                 (Path(folder) / mesa.LIBRARIES / "libvulkan_lvp.so").resolve())


if __name__ == "__main__":
    unittest.main()
