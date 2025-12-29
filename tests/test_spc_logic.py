import unittest
import numpy as np
import sys
import os

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from cpp_spc.core.spc_engine import SPCEngine

class TestSPCEngine(unittest.TestCase):
    def test_basic_calculations(self):
        # AIAG Reference Example (approximate values for sanity check)
        # Let's use a synthetic dataset where we know the answer.
        # Target 10.0, Sigma 1.0.
        # Subgroup size 5.
        
        # Create perfect data centered at 10.0 with range 2.0
        # SG 1: [9.0, 10.0, 11.0, 10.0, 10.0] -> Mean 10.0, Range 2.0
        data = [
            9.0, 10.0, 11.0, 10.0, 10.0,
            9.0, 10.0, 11.0, 10.0, 10.0
        ]
        
        usl = 13.0
        lsl = 7.0
        
        engine = SPCEngine(data, us=usl, ls=lsl, subgroup_size=5)
        res = engine.get_results()
        
        self.assertEqual(res['n'], 5)
        self.assertAlmostEqual(res['x_double_bar'], 10.0)
        self.assertAlmostEqual(res['r_bar'], 2.0)
        
        # d2 for n=5 is 2.326
        d2 = 2.326
        sigma_within = 2.0 / d2 # ~0.8598
        self.assertAlmostEqual(res['sigma_within'], sigma_within, places=4)
        
        # Cp = (USL - LSL) / 6*Sigma
        # Cp = 6.0 / (6 * 0.8598) = 1 / 0.8598 = 1.163
        cp = 6.0 / (6 * sigma_within)
        self.assertAlmostEqual(res['cp'], cp, places=4)
        
        # Cpk: Mean is 10.0 (Centered). So Cpk = Cp
        self.assertAlmostEqual(res['cpk'], cp, places=4)
        
        print("SPC Logic Test Passed!")

if __name__ == '__main__':
    unittest.main()
