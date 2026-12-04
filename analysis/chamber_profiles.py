"""Interpolate experimental fractions in Extended Data Fig. 8 of Matreux et al."""
import csv
import hashlib
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parents[1] / "data/matreux/41586_2024_7193_MOESM14_ESM.xlsx"
SHA256 = "4d410268374d59273c8e12ac9f6093aa23acde3b0a8d80ec04e968b9baadbcb0"


def profiles():
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != SHA256:
        raise ValueError("the source workbook differs from the audited edition")
    with ZipFile(SOURCE) as workbook:
        strings = [node.findtext(".//{*}t") for node in ET.fromstring(workbook.read("xl/sharedStrings.xml"))]
        sheet = ET.fromstring(workbook.read("xl/worksheets/sheet1.xml"))
    for row in sheet.findall(".//{*}row"):
        index = row.get("r")
        if int(index) < 5:
            continue
        cells = {c.get("r"): c.findtext("{*}v") for c in row.findall("{*}c")}
        if cells.get("A" + index) is None:
            continue
        species = strings[int(cells["A" + index])]
        values = [float(cells[column + index]) for column in "CDEF"]
        if min(values) <= 0:
            raise ValueError(f"{species} has a nonpositive value and needs an exclusion record")
        yield species, index, values


def export(stream):
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["species", "observed_cell", "observed", "endpoint_log", "uniform",
                     "endpoint_linear", "normalization_only"])
    for species, index, values in profiles():
        top, second, third, bottom = values
        for position, observed, column in ((1, second, "D"), (2, third, "E")):
            fraction = position / 3
            log = math.exp((1-fraction)*math.log(top) + fraction*math.log(bottom))
            linear = (1-fraction)*top + fraction*bottom
            mid_mean = (4-top-bottom)/2
            writer.writerow([species, column+index, observed, f"{log:.9f}", 1,
                             f"{linear:.9f}", f"{mid_mean:.9f}"])


if __name__ == "__main__":
    export(sys.stdout)
