MODELS = {
    "M00": "Full53-Residual-G", "M10": "Calendar-Residual-G",
    "M01": "Scale-all-G", "M11": "Calendar-Scale-G",
    "MX": "Calendar-Scale-M", "Q": "QR-Calendar-ECC", "H": "Full53-Load-G",
}
MEMORY = ["Original12", "Lag1Full29", "Lag1Lag7Full53"]
PAIRS = [
    ("A", "calendar", "M00", "M10"),
    ("A", "scale_original", "M00", "M01"),
    ("A", "scale_calendar", "M10", "M11"),
    ("A", "combination", "M00", "M11"),
    ("A", "historical_anchor", "H", "M11"),
    ("B", "mixed", "M11", "MX"),
    ("B", "quantile", "Q", "M11"),
]
COUNTRY = {"UCI-fixed": "PT", "AT": "AT", "BE": "BE", "CH": "CH",
           "CZ": "CZ", "ES": "ES", "FR": "FR", "NESO-GB": "GB", "AEMO-SA": "AU"}
FAMILY = {"UCI-fixed": "UCI", "GEFCom": "GEFCom", "NESO-GB": "NESO",
          "AEMO-SA": "AEMO", **{s: "OPSD" for s in ["AT", "BE", "CH", "CZ", "ES", "FR"]}}
