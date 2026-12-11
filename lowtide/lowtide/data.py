"""Reference tables. Every number here is an approximation; override it on the CLI.

GPU board power is the vendor TDP; peak throughput is dense BF16/FP16 tensor
TFLOPS (no sparsity). Grid intensities are rounded annual averages of
electricity-generation emissions (gCO2e/kWh) from Ember's yearly electricity
data (2023). Real-time intensity can be 2-5x higher or lower than the average.
"""

# key: (display name, board power in watts, peak dense BF16 TFLOPS)
GPUS = {
    "b200":      ("NVIDIA B200",          1000, 2250),
    "h200":      ("NVIDIA H200",           700,  989),
    "h100":      ("NVIDIA H100 SXM",       700,  989),
    "h100-pcie": ("NVIDIA H100 PCIe",      350,  756),
    "a100":      ("NVIDIA A100 SXM",       400,  312),
    "a100-pcie": ("NVIDIA A100 PCIe",      300,  312),
    "l40s":      ("NVIDIA L40S",           350,  362),
    "l4":        ("NVIDIA L4",              72,  121),
    "v100":      ("NVIDIA V100 SXM2",      300,  125),
    "t4":        ("NVIDIA T4",              70,   65),
    "rtx4090":   ("NVIDIA RTX 4090",       450,  165),
    "mi300x":    ("AMD Instinct MI300X",   750, 1307),
}

# key: (display name, gCO2e per kWh, annual average)
GRIDS = {
    "world": ("World average",   480),
    "is":    ("Iceland",          28),
    "no":    ("Norway",           30),
    "se":    ("Sweden",           41),
    "fr":    ("France",           56),
    "br":    ("Brazil",          100),
    "ca":    ("Canada",          140),
    "gb":    ("United Kingdom",  230),
    "eu":    ("European Union",  250),
    "ie":    ("Ireland",         290),
    "us":    ("United States",   370),
    "de":    ("Germany",         380),
    "sg":    ("Singapore",       470),
    "jp":    ("Japan",           480),
    "au":    ("Australia",       550),
    "cn":    ("China",           580),
    "pl":    ("Poland",          660),
    "in":    ("India",           710),
    "za":    ("South Africa",    710),
}

DEFAULT_PUE = 1.2        # power usage effectiveness of a modern hyperscale data center
DEFAULT_WUE = 1.8        # litres of on-site cooling water per kWh (industry average)
DEFAULT_DRAW = 0.8       # average fraction of board power drawn under sustained load
DEFAULT_MFU = {"train": 0.40, "infer": 0.20}   # model FLOPs utilization

CAR_KG_PER_KM = 0.25     # average US gasoline passenger car, ~400 g/mile (EPA)
HOME_KWH_PER_YEAR = 10_800   # average US household electricity use (EIA)
