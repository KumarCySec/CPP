import numpy as np

# SPC Constants (n=2 to n=10)
# Index n (0-1 unused, starts at 2)
# Ref: AIAG
SPC_CONSTANTS = {
    2:  {'A2': 1.880, 'D3': 0.0, 'D4': 3.267, 'd2': 1.128},
    3:  {'A2': 1.023, 'D3': 0.0, 'D4': 2.574, 'd2': 1.693},
    4:  {'A2': 0.729, 'D3': 0.0, 'D4': 2.282, 'd2': 2.059},
    5:  {'A2': 0.577, 'D3': 0.0, 'D4': 2.114, 'd2': 2.326},
    6:  {'A2': 0.483, 'D3': 0.0, 'D4': 2.004, 'd2': 2.534},
    7:  {'A2': 0.419, 'D3': 0.076, 'D4': 1.924, 'd2': 2.704},
    8:  {'A2': 0.373, 'D3': 0.136, 'D4': 1.864, 'd2': 2.847},
    9:  {'A2': 0.337, 'D3': 0.184, 'D4': 1.816, 'd2': 2.970},
    10: {'A2': 0.308, 'D3': 0.223, 'D4': 1.777, 'd2': 3.078},
}

class SPCEngine:
    def __init__(self, data_list, us, ls, subgroup_size=5):
        """
        data_list: List of float measurements
        us: Upper Specification Limit (UTL)
        ls: Lower Specification Limit (LTL)
        subgroup_size: n
        """
        self.raw_data = np.array(data_list)
        self.usl = us
        self.lsl = ls
        self.n = subgroup_size
        
        self.valid = len(self.raw_data) >= self.n
        
        self.stats = {}
        if self.valid:
            self._calculate()

    def _calculate(self):
        # 1. Subgrouping
        # Truncate to multiple of n
        count = len(self.raw_data)
        n_subgroups = count // self.n
        truncated_data = self.raw_data[:n_subgroups * self.n]
        
        # Reshape to (M, n)
        subgroups = truncated_data.reshape(n_subgroups, self.n)
        
        # 2. X-bar and R per subgroup
        x_bars = np.mean(subgroups, axis=1) # Mean of each row
        rs = np.ptp(subgroups, axis=1)      # Range (Max-Min) of each row
        
        # 3. Global Averages
        x_double_bar = np.mean(x_bars)
        r_bar = np.mean(rs)
        
        # 4. Constants
        consts = SPC_CONSTANTS.get(self.n, SPC_CONSTANTS[5])
        a2 = consts['A2']
        d3 = consts['D3']
        d4 = consts['D4']
        d2 = consts['d2']
        
        # 5. Control Limits
        ucl_x = x_double_bar + (a2 * r_bar)
        lcl_x = x_double_bar - (a2 * r_bar)
        
        ucl_r = d4 * r_bar
        lcl_r = d3 * r_bar
        
        # 6. Process Capability (Sigma Within)
        # Sigma_hat = R_bar / d2
        sigma_within = r_bar / d2
        
        if sigma_within > 0:
            cp = (self.usl - self.lsl) / (6 * sigma_within)
            cpu = (self.usl - x_double_bar) / (3 * sigma_within)
            cpl = (x_double_bar - self.lsl) / (3 * sigma_within)
            cpk = min(cpu, cpl)
        else:
            cp, cpk = 0.0, 0.0

        # 7. Process Performance (Sigma Overall)
        # Standard Deviation of ALL data (Sample Std Dev, ddof=1)
        sigma_overall = np.std(self.raw_data, ddof=1)
        
        if sigma_overall > 0:
            pp = (self.usl - self.lsl) / (6 * sigma_overall)
            ppu = (self.usl - np.mean(self.raw_data)) / (3 * sigma_overall) # Use overall mean
            ppl = (np.mean(self.raw_data) - self.lsl) / (3 * sigma_overall)
            ppk = min(ppu, ppl)
        else:
            pp, ppk = 0.0, 0.0
            
        self.stats = {
            'x_bars': x_bars.tolist(),
            'rs': rs.tolist(),
            'x_double_bar': float(x_double_bar),
            'r_bar': float(r_bar),
            'ucl_x': float(ucl_x),
            'lcl_x': float(lcl_x),
            'ucl_r': float(ucl_r),
            'lcl_r': float(lcl_r),
            'sigma_within': float(sigma_within),
            'sigma_overall': float(sigma_overall),
            'cp': float(cp),
            'cpk': float(cpk),
            'pp': float(pp),
            'ppk': float(ppk),
            'subgroups': subgroups.tolist(),
            # Histogram Data
            'histogram_data': self.raw_data.tolist(),
            'min': float(np.min(self.raw_data)),
            'max': float(np.max(self.raw_data)),
            'range': float(np.ptp(self.raw_data)),
            
            # Process Metrics
            'process_width': float(6 * sigma_overall), # P
            'spec_width': float(self.usl - self.lsl), # S
            'design_center': float((self.usl + self.lsl) / 2), # D
            'shift': float(x_double_bar - ((self.usl + self.lsl) / 2)), # Shift from D
            
            # Constants
            'n': self.n,
            'd2': consts['d2'],
            'A2': consts['A2'],
            'D3': consts['D3'],
            'D4': consts['D4']
        }

    def get_results(self):
        return self.stats
