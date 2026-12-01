"""Focused regressions against the pinned upstream source trees, when supplied."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class WaferSpacePatches(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('WAFER_SPEF_TCL'), 'set WAFER_SPEF_TCL to LibreLane io.tcl')
    def test_single_corner_sta_loads_top_and_both_macro_spef_formats(self):
        script = r'''
proc log_cmd {args} { lappend ::calls $args }
proc get_cells {args} { return {legacy} }
proc get_property {cell property} {
    if {$property eq "ref_name"} { return legacy_module }
    return legacy
}
set ::calls {}
set ::env(_CURRENT_CORNER_NAME) typical
set ::env(_CURRENT_SPEF_BY_CORNER) top.spef
set ::env(_CURRENT_CORNER_SPEFS) {{macro macro.spef}}
set ::env(_CURRENT_CORNER_EXTRA_SPEFS_BACKCOMPAT) {{legacy_module legacy.spef}}
read_spefs
set expected {{read_spef top.spef} {read_spef -path macro macro.spef} {read_spef -path legacy legacy.spef}}
if {$::calls ne $expected} { error "unexpected SPEF reads: $::calls" }
'''
        upstream = Path(os.environ['WAFER_SPEF_TCL']).read_text()
        # Source only the procedures that are under test, without requiring OpenROAD.
        functions = upstream[upstream.index('proc lshift {'):upstream.index('proc read_pnr_libs {')]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'spef.tcl'
            path.write_text(functions + script)
            result = subprocess.run(['tclsh', path], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(os.environ.get('WAFER_CHECK_SIZE'), 'set WAFER_CHECK_SIZE to precheck check_size.py')
    def test_precheck_checks_real_gds_layer_numbers(self):
        import pya

        cases = [(None, None), ('ESD', (24, 0)), ('FuseWindow_D', (96, 1)),
                 ('POLYFUSE', (220, 0)), ('GUARD_RING_MK', None)]
        with tempfile.TemporaryDirectory() as tmp:
            for diagnostic, forbidden in cases:
                with self.subTest(layer=diagnostic):
                    layout = pya.Layout()
                    layout.dbu = 0.001
                    top = layout.create_cell('top')
                    top.shapes(layout.layer(1, 0)).insert(pya.Box(0, 0, 3932000, 5122000))
                    if diagnostic != 'GUARD_RING_MK':
                        top.shapes(layout.layer(167, 5)).insert(pya.Box(0, 0, 1000, 1000))
                    if forbidden:
                        top.shapes(layout.layer(*forbidden)).insert(pya.Box(0, 0, 1000, 1000))
                    gds = Path(tmp) / 'test.gds'
                    layout.write(str(gds))
                    result = subprocess.run([sys.executable, os.environ['WAFER_CHECK_SIZE'], gds,
                                             '--slot', '1x1'], capture_output=True, text=True)
                    if diagnostic is None:
                        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    else:
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn(f'[Error]: {diagnostic}:', result.stdout)
