
import os
import re
import csv
import pandas as pd
from datetime import datetime
from typing import Optional


HLA_C_C1 = {
    "C*01", "C*03", "C*07", "C*08", "C*12", "C*13", "C*14", "C*16",
}


def c_supertype(allele: Optional[str]) -> Optional[str]:
    if not allele or allele in ("-", "nan", ""):
        return None
    m = re.match(r"(C\*\d+)", allele)
    if not m:
        return None
    prefix = m.group(1)
    return "C1" if prefix in HLA_C_C1 else "C2"


def _fmt_date(val) -> str:
    if pd.isna(val) or str(val).strip() in ("", "nan", "NaT"):
        return ""
    if isinstance(val, datetime):
        return val.strftime("%d-%m-%Y")
    s = str(val).strip()
    parts = re.split(r"[/\-]", s)
    if len(parts) == 3:
        a, b, c = parts[0].strip(), parts[1].strip(), parts[2].strip()
        if len(a) == 4:
            yyyy, mm, dd = a, b, c
        else:
            dd, mm, yyyy = a, b, c
        return f"{dd.zfill(2)}-{mm.zfill(2)}-{yyyy}"
    return s


def _clean_str(val) -> str:
    if pd.isna(val) or str(val).strip() in ("nan", "NaT", "None"):
        return ""
    return str(val).strip()


def _norm_col(s) -> str:
    return re.sub(r'\s+', ' ', str(s).strip().lower())


_PREFIX_MAP = {
    "mr":     "Mr",
    "mrs":    "Mrs",
    "ms":     "Ms",
    "master": "Master",
    "dr":     "Dr",
}


def _sentence_case(val) -> str:
    s = _clean_str(val)
    if not s:
        return s

    s = re.sub(r'^(mr|mrs|ms|master|dr)\.(\S)', r'\1 \2', s, flags=re.IGNORECASE)
    s = re.sub(r'^(mr|mrs|ms|master|dr)\.\s+', r'\1 ', s, flags=re.IGNORECASE)

    words = s.split()
    if not words:
        return s

    first_key = words[0].rstrip('.').lower()
    if first_key in _PREFIX_MAP:
        prefix    = _PREFIX_MAP[first_key]
        remaining = words[1:]
        if not remaining:
            return prefix
        fn = remaining[0].lower()
        fn = fn[0].upper() + fn[1:] if fn else fn
        rest = [w.lower() for w in remaining[1:]]
        return " ".join([prefix, fn] + rest)

    lowered = [w.lower() for w in words]
    lowered[0] = lowered[0][0].upper() + lowered[0][1:] if lowered[0] else lowered[0]
    result = " ".join(lowered)
    result = re.sub(r'\.([a-z])', lambda m: '.' + m.group(1).upper(), result)
    return result


def _clean_allele(val, max_fields: int = 3) -> Optional[str]:
    s = _clean_str(val)
    if s in ("-", "", "nan"):
        return None
    if re.sub(r"\s+", "", s).lower() == "insufficientdata":
        return None
    if "*" in s:
        prefix, fields_str = s.split("*", 1)
        fields = fields_str.split(":")
        s = prefix + "*" + ":".join(fields[:max_fields])
    return s


# RPL reports show allele calls truncated to 3 fields (e.g. "A*01:01:01"), but
# the RPL allele-detail workbook (see build_allele_detail_workbook) shows the
# full, un-truncated calls the typing software reported — up to 4 fields
# (e.g. "A*01:01:01:01") — so every parser below also keeps a "hla_full"
# dict alongside "hla", built the same way but with max_fields=4.
ALLELE_DETAIL_MAX_FIELDS = 4


def _split_alleles(raw: str, max_fields: int = 3):
    raw = raw.strip().strip('"').strip("'")
    raw = raw.split("|")[0].strip()
    parts = [p.strip() for p in re.split(r"[,;]", raw) if p.strip()]
    a1 = _clean_allele(parts[0], max_fields) if len(parts) > 0 else None
    a2 = _clean_allele(parts[1], max_fields) if len(parts) > 1 else None
    if a1 and a2 and a1 == a2:
        a2 = None
    return a1, a2



def _parse_miniseq_results(df_result: pd.DataFrame) -> dict:
    header_row = None
    for i, row in df_result.iterrows():
        if str(row.iloc[0]).strip() == "SampleName":
            header_row = i
            break
    if header_row is None:
        return {}

    df = df_result.iloc[header_row:].copy()
    df.columns = df.iloc[0]
    df = df.iloc[1:].reset_index(drop=True)

    locus_cols = {
        "A":    ("A/1",    "A/2"),
        "B":    ("B/1",    "B/2"),
        "C":    ("C/1",    "C/2"),
        "DPB1": ("DPB1/1", "DPB1/2"),
        "DQB1": ("DQB1/1", "DQB1/2"),
        "DRB1": ("DRB1/1", "DRB1/2"),
    }

    results = {}
    for _, row in df.iterrows():
        sample = _clean_str(row.get("SampleName", ""))
        if not sample or sample == "nan":
            continue
        hla = {}
        hla_full = {}
        for locus, (c1, c2) in locus_cols.items():
            raw1, raw2 = str(row.get(c1, "-")), str(row.get(c2, "-"))
            a1, a2 = _clean_allele(raw1), _clean_allele(raw2)
            a1f, a2f = _clean_allele(raw1, ALLELE_DETAIL_MAX_FIELDS), _clean_allele(raw2, ALLELE_DETAIL_MAX_FIELDS)
            if a1 and not a2:
                a2 = a1
            if a1f and not a2f:
                a2f = a1f
            hla[locus] = [a1, a2]
            hla_full[locus] = [[a1f] if a1f else [], [a2f] if a2f else []]
        remarks = _clean_str(row.get("Comments", ""))
        results[sample] = {"hla": hla, "hla_full": hla_full, "remarks": remarks}

    return results



def _extract_surfseq_key(barcode: str) -> Optional[str]:
    """
    Pull the lab identifier out of a "complete csv data" barcode/sample name.
    The GenDx export has used two different conventions for this identifier:
    a raw numeric sample number (e.g. "...HLA-260169552_L00_R1" -> "260169552",
    optionally with a "-RPT" repeat marker to drop: "...HLA-260169552-RPT_L00_R1"
    -> "260169552") and, in newer exports, the alphanumeric Patient ID/PIN itself
    (e.g. "...HLA-ACL0000039408_L00_R1" -> "ACL0000039408"). Both share the same
    shape — an ID sitting right after "HLA-", before an optional "-XXXX" suffix
    and/or the "_L<lane>_R<read>" tail — so one pattern covers both.
    """
    m = re.search(r"HLA-([A-Za-z0-9]+)(?:-[A-Z]+)?(?:_L\d+_R\d+)?$", barcode, re.IGNORECASE)
    if m:
        return m.group(1)
    m = re.search(r"[_\-]([A-Za-z0-9]{4,})[_\-]", barcode)
    return m.group(1) if m else None


def _parse_surfseq_results(df_csv: pd.DataFrame) -> dict:
    """
    Parse the "complete csv data" sheet of a SURFSEQ software-report-prepare
    workbook. Handles two layouts the export has used:
      - clean columns: Sample name | Locus | Typing Result
      - legacy jammed:  `barcode;"Locus";"a1, a2"` crammed into one or two cells
    Returns: { patient_id_or_sample_num: {"hla": {locus: [a1, a2]}, "remarks": ""} }
    """
    LOCUS_MAP = {
        "HLA_A": "A", "HLA_B": "B", "HLA_C": "C",
        "DRB1": "DRB1", "DRB3": "DRB3", "DRB4": "DRB3", "DRB5": "DRB3",
        "DQB1": "DQB1", "DPB1": "DPB1",
    }

    raw_results = {}
    ncols = df_csv.shape[1]

    def _add(key, locus, allele_tokens):
        if not key or not locus or not allele_tokens:
            return
        raw_results.setdefault(key, {}).setdefault(locus, []).extend(allele_tokens)

    for _, row in df_csv.iterrows():
        col_a = str(row.iloc[0]).strip() if pd.notna(row.iloc[0]) else ""
        if not col_a or col_a == "nan" or col_a.lower() == "sample name":
            continue

        if ";" not in col_a:
            # Clean columnar layout: Sample name | Locus | Typing Result
            if ncols < 3:
                continue
            locus_raw = str(row.iloc[1]).strip() if pd.notna(row.iloc[1]) else ""
            allele_field = str(row.iloc[2]).strip() if pd.notna(row.iloc[2]) else ""
            locus = LOCUS_MAP.get(locus_raw.upper())
            if not locus or not allele_field:
                continue
            a1, a2 = _split_alleles(allele_field)
            key = _extract_surfseq_key(col_a)
            _add(key, locus, [a for a in (a1, a2) if a])
            continue

        # Legacy jammed layout
        col_b = str(row.iloc[1]).strip() if ncols > 1 and pd.notna(row.iloc[1]) else ""
        raw_tokens = [t.strip().strip('"').strip("'") for t in col_a.split(";")]
        if col_b and col_b not in ("nan", ""):
            raw_tokens.append(col_b.strip().strip('"').strip("'"))

        barcode = raw_tokens[0] if raw_tokens else ""

        clean_tokens = []
        for t in raw_tokens[1:]:
            if not t:
                continue
            if re.search(r"_R[12]\b", t, re.I):
                continue
            if re.match(r"\d{6,}", t):
                continue
            clean_tokens.append(t)

        locus_raw = clean_tokens[0] if clean_tokens else ""
        locus = LOCUS_MAP.get(locus_raw)
        if not locus:
            continue

        raw_allele_tokens = [t for t in clean_tokens[1:] if t and t not in ("-", "nan")]
        if not raw_allele_tokens:
            continue

        allele_tokens = []
        for tok in raw_allele_tokens:
            sub = [s for s in tok.split() if s and "*" in s]
            if len(sub) > 1:
                allele_tokens.extend(sub)
            else:
                allele_tokens.append(tok)
        if not allele_tokens:
            continue

        key = _extract_surfseq_key(barcode)
        _add(key, locus, allele_tokens)

    results = {}
    for key, loci in raw_results.items():
        hla = {}
        hla_full = {}
        for locus, allele_list in loci.items():
            a1f = _clean_allele(allele_list[0], ALLELE_DETAIL_MAX_FIELDS)
            if len(allele_list) == 1:
                a1 = _clean_allele(allele_list[0])
                a2 = a1
                a2f = a1f
            else:
                a1 = _clean_allele(allele_list[0])
                a2 = _clean_allele(allele_list[1]) if len(allele_list) > 1 else None
                a2f = _clean_allele(allele_list[1], ALLELE_DETAIL_MAX_FIELDS) if len(allele_list) > 1 else None
                if not a2 or a1 == a2:
                    a2 = a1
                if not a2f or a1f == a2f:
                    a2f = a1f
            hla[locus] = [a1, a2]
            hla_full[locus] = [[a1f] if a1f else [], [a2f] if a2f else []]
        results[key] = {"hla": hla, "hla_full": hla_full, "remarks": ""}

    return results


def _extract_sample_id(sample_name: str) -> Optional[str]:
    """
    Pull the lab sample identifier out of a result-file sample name, e.g.
        "202606..._HLA-260667052_L00_R1"        -> "260667052"
        "202606..._HLA-260739312-RPT_L00_R1"    -> "260739312-RPT"
        "202606..._HLA-MrANKIT-PB_L00_R1"        -> "MrANKIT-PB"
    Falls back to the full string if the "HLA-...-_L<n>_R<n>" shape isn't present.
    """
    s = str(sample_name or "").strip()
    if not s:
        return None
    m = re.search(r"HLA-(.+?)(?:_L\d+_R\d+)?$", s, re.IGNORECASE)
    return m.group(1) if m else s


def _norm_sample_id(s) -> str:
    return str(s or "").strip().upper()


def _parse_long_format_result_csv(filepath: str) -> dict:
    """
    Parse the semicolon-quoted long-format HLA result CSV exported with one row per
    locus per sample, e.g. a row like: Sample name;Locus;Typing Result, with values
    such as 202606..._HLA-260667052_L00_R1;HLA_A;A*02:01:01:01, A*24:02:01:02.
    Returns: { sample_name: {"hla": {locus: [a1, a2]}, "remarks": "", "sample_ids": [...]} }
    """
    LOCUS_MAP = {
        "HLA_A": "A", "HLA_B": "B", "HLA_C": "C",
        "DRB1": "DRB1", "DRB3": "DRB3", "DRB4": "DRB3", "DRB5": "DRB3",
        "DQB1": "DQB1", "DPB1": "DPB1",
    }

    with open(filepath, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
        rows = list(csv.reader(f))

    results = {}
    for fields in rows:
        if not fields or not fields[0].strip():
            continue
        combined = fields[0] + ("," + fields[1] if len(fields) > 1 and fields[1].strip() else "")
        combined = combined.replace('"', "")
        parts = combined.split(";")
        if len(parts) < 3:
            continue
        sample_name = parts[0].strip()
        if sample_name.lower() == "sample name":
            continue
        locus = LOCUS_MAP.get(parts[1].strip())
        if not locus:
            continue
        joined = ";".join(parts[2:])
        a1, a2 = _split_alleles(joined)
        a1f, a2f = _split_alleles(joined, ALLELE_DETAIL_MAX_FIELDS)
        if not a2:
            a2 = a1
        if not a2f:
            a2f = a1f
        results.setdefault(sample_name, {"hla": {}, "hla_full": {}, "remarks": ""})
        results[sample_name]["hla"][locus] = [a1, a2]
        results[sample_name]["hla_full"][locus] = [[a1f] if a1f else [], [a2f] if a2f else []]

    for sample_name, entry in results.items():
        entry["sample_ids"] = list({sample_name, _extract_sample_id(sample_name)} - {None, ""})

    return results


def _allele_locus(value: Optional[str]) -> Optional[str]:
    """
    An allele string always carries its true locus as the prefix before '*'
    (e.g. "B*52:01:01" -> "B", or "HLA-A*02:11:01" -> "A" in ambiguity-dump text).
    """
    if not value or "*" not in value:
        return None
    prefix = value.split("*", 1)[0].strip().upper()
    if prefix.startswith("HLA-"):
        prefix = prefix[4:]
    return prefix or None


def _allele_locus_ok(value: Optional[str], expected_locus: str) -> bool:
    locus = _allele_locus(value)
    return locus is None or locus == expected_locus


# Fixed relative order of the 12 per-locus allele columns in the wide-format
# Result CSV, regardless of where they start (see _find_locus_block_start).
_WIDE_LOCUS_SEQUENCE = ["A", "A", "B", "B", "C", "C", "DPB1", "DPB1", "DQB1", "DQB1", "DRB1", "DRB1"]


def _find_locus_block_start(row: list, min_start: int = 2) -> Optional[int]:
    """
    Locate where the 12 consecutive per-locus allele fields begin in a row by
    finding the first position whose own allele prefixes match the expected
    A,A,B,B,C,C,DPB1,DPB1,DQB1,DQB1,DRB1,DRB1 sequence.

    The header usually declares these columns at a fixed offset (4, after
    BarcodeId/SampleName/Approve/Confirm), but some rows are missing the
    Approve/Confirm flags entirely, which shifts every allele column two
    positions early, and some exports have no BarcodeId column at all, which
    shifts it further. Since each allele carries its own locus in its prefix,
    scanning for that sequence finds the true start regardless of how many
    leading columns are present, instead of trusting a fixed position blindly.
    `min_start` lets the caller anchor the scan just after the columns it has
    already located from the header (e.g. right after SampleName).
    """
    max_start = len(row) - len(_WIDE_LOCUS_SEQUENCE)
    for start in range(min_start, min(max_start, min_start + 6) + 1):
        if all(_allele_locus(row[start + off].strip()) in (expected, None)
               for off, expected in enumerate(_WIDE_LOCUS_SEQUENCE)):
            # Require at least one real prefix match in the window so an
            # all-blank stretch doesn't count as a false-positive anchor.
            if any(_allele_locus(row[start + off].strip()) == expected
                   for off, expected in enumerate(_WIDE_LOCUS_SEQUENCE)):
                return start
    return None


def _norm_header_cell(h) -> str:
    return re.sub(r'[^a-z0-9]', '', str(h or '').lower())


def _parse_wide_format_result_csv(filepath: str) -> dict:
    """
    Parse the wide-format HLA result CSV with one row per sample, e.g.:
        BarcodeId,SampleName,Approve,Confirm,A/1,A/2,B/1,B/2,C/1,C/2,DPB1/1,DPB1/2,DQB1/1,DQB1/2,DRB1/1,DRB1/2,Comments
    or the leaner variant some exports use with no BarcodeId/Approve/Confirm at all:
        SampleName,A/1,A/2,B/1,B/2,C/1,C/2,DPB1/1,DPB1/2,DQB1/1,DQB1/2,DRB1/1,DRB1/2,Comments
    Returns: { sample_name: {"hla": {locus: [a1, a2]}, "remarks": "", "sample_ids": [...]} }

    Uses csv.reader (not pandas) so that the Comments column — which can contain
    thousands of unquoted characters including commas and bare newlines — does NOT
    cause pandas to mis-split every patient row across hundreds of sub-rows and
    shift allele values into wrong column positions.

    The SampleName (and, if present, BarcodeId) column is located by header name
    rather than assumed at a fixed position, since some exports omit BarcodeId
    entirely and start straight at SampleName.
    """
    results = {}
    with open(filepath, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f)
        rows = list(reader)
    if not rows:
        return results

    header_norm = [_norm_header_cell(h) for h in rows[0]]
    col_sample = header_norm.index("samplename") if "samplename" in header_norm else 1
    col_barcode = header_norm.index("barcodeid") if "barcodeid" in header_norm else None
    min_start = col_sample + 1
    min_row_len = min_start + len(_WIDE_LOCUS_SEQUENCE)

    for i, row in enumerate(rows):
        if i == 0:
            continue  # skip header
        if len(row) < min_row_len:
            continue  # continuation row from a split multi-line Comments field
        sample = row[col_sample].strip()
        if not sample or sample.lower() in ("samplename", "nan", ""):
            continue  # still a continuation / junk row
        barcode = row[col_barcode].strip() if col_barcode is not None and col_barcode < len(row) else ""

        start = _find_locus_block_start(row, min_start=min_start)
        hla = {}
        hla_full = {}
        if start is None:
            print(f"[hla_data_parser] WARNING: sample '{sample}' — couldn't locate its "
                  f"allele columns at all (row likely misaligned/corrupted); left blank.")
            hla = {locus: [None, None] for locus in ("A", "B", "C", "DPB1", "DQB1", "DRB1")}
            hla_full = {locus: [[], []] for locus in ("A", "B", "C", "DPB1", "DQB1", "DRB1")}
        else:
            if start != min_start:
                print(f"[hla_data_parser] INFO: sample '{sample}' allele columns started "
                      f"at position {start} instead of the expected {min_start} (row is "
                      f"missing leading columns, e.g. Approve/Confirm) — recovered by "
                      f"locating alleles by their own locus prefix.")
            for idx, locus in enumerate(("A", "B", "C", "DPB1", "DQB1", "DRB1")):
                i1, i2 = start + idx * 2, start + idx * 2 + 1
                raw1, raw2 = row[i1].strip(), row[i2].strip()
                a1, a2 = _clean_allele(raw1), _clean_allele(raw2)
                a1f, a2f = _clean_allele(raw1, ALLELE_DETAIL_MAX_FIELDS), _clean_allele(raw2, ALLELE_DETAIL_MAX_FIELDS)
                if a1 and not a2:
                    a2 = a1
                if a1f and not a2f:
                    a2f = a1f
                hla[locus] = [a1, a2]
                hla_full[locus] = [[a1f] if a1f else [], [a2f] if a2f else []]

        results[sample] = {
            "hla": hla,
            "hla_full": hla_full,
            # NOTE: the "Comments" column is the genotyping software's raw
            # allele-ambiguity dump (thousands of characters), not a clinical
            # remark — never surface it as report "remarks".
            "remarks": "",
            "sample_ids": [s for s in (sample, barcode) if s],
        }
    return results


_XLSX_LOCUS_HEADERS = {
    "HLA-A": "A", "HLA-B": "B", "HLA-C": "C",
    "HLA-DRB1": "DRB1", "HLA-DRB3": "DRB3", "HLA-DRB4": "DRB4", "HLA-DRB5": "DRB5",
    "HLA-DQA1": "DQA1", "HLA-DQB1": "DQB1", "HLA-DPA1": "DPA1", "HLA-DPB1": "DPB1",
}

# "FBA72819_pass_ANANTHI_d77fed5a_fc258e15_0_2026-10-11_18-15-11" -> "ANANTHI"
_XLSX_SAMPLE_RE = re.compile(
    r"^.*?_pass_(.+?)_[0-9a-f]{8}_[0-9a-f]{8}_\d+_\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}$",
    re.IGNORECASE,
)

# "RIPANI_DEBBARMA_GRF0000003724" -> ("RIPANI_DEBBARMA", "GRF0000003724");
# a repeat-sample marker before the ID ("PUSHPA_RPT_AVD0000003760") is dropped.
_XLSX_NAME_ID_RE = re.compile(r"^(.*?)(?:_RPT)?_([A-Z]{3}\d{10})$", re.IGNORECASE)


def _split_name_and_id(short: str):
    m = _XLSX_NAME_ID_RE.match(short)
    if not m or not m.group(1):
        return short, short
    return m.group(1), m.group(2).upper()


def _clean_xlsx_allele(val, max_fields: int = 3) -> Optional[str]:
    s = _clean_str(val)
    if s.upper().startswith("HLA-"):
        s = s[4:]
    return _clean_allele(s, max_fields)


def _parse_allele_table_xlsx(filepath: str) -> dict:
    """
    Parse the "Table export" result workbook. Two sheet layouts are in use:

      (a) 3 columns per locus, with a sub-header row naming them:
          row 1: Sample | Allele | HLA-A (3 cols) | HLA-B | ... | HLA-DPB1
          row 2:        |        | P group | G group | Allele | ...
          row 3+: sample (merged) | "Allele 1" (merged) | P | G | full allele | ...
          Each allele sub-block lists every allele the software could not rule
          out; only the FIRST row of the block (the reported allele) is used,
          from the "Allele" column of each locus.

      (b) 1 column per locus, no sub-header row -- the value sits directly
          under the locus' own header, and row 2 is already the first
          sample's data:
          row 1: Sample | Allele | HLA-A | HLA-B | ... | HLA-DRB5
          row 2+: sample (merged) | "Allele 1" (merged) | HLA-A*02:... | ...

    Layout (b) is detected by the absence of any literal "Allele" sub-header
    cell under a recognized locus header; mistaking it for (a) would read
    every locus' value from two columns to its right.

    Handles all 11 loci (A, B, C, DRB1, DRB3/4/5, DQA1, DQB1, DPA1, DPB1);
    loci absent from the sheet are skipped.
    Returns: { sample_name: {"hla": {locus: [a1, a2]}, "remarks": "", "sample_ids": [...],
                             "all_loci": True} }
    """
    from openpyxl import load_workbook
    wb = load_workbook(filepath, read_only=False, data_only=True)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return {}

    header_loci = []  # (locus, header_col) pairs recognized in row 0
    for ci, h in enumerate(rows[0]):
        locus = _XLSX_LOCUS_HEADERS.get(_clean_str(h).upper())
        if locus:
            header_loci.append((locus, ci))
    if not header_loci:
        return {}

    row1 = rows[1] if len(rows) > 1 else []
    has_subheader = any(
        _norm_header_cell(row1[ci + off]) == "allele"
        for _, ci in header_loci for off in range(3) if ci + off < len(row1)
    )
    data_start = 2 if has_subheader else 1

    locus_col = {}
    if has_subheader:
        # Layout (a): locate each locus' "Allele" column among its 3; a locus
        # whose own sub-header cell isn't literally "Allele" (e.g. a ragged
        # sheet) falls back to the historical 3rd-column assumption.
        for locus, ci in header_loci:
            for off in range(3):
                sub = row1[ci + off] if ci + off < len(row1) else None
                if _norm_header_cell(sub) == "allele":
                    locus_col[locus] = ci + off
                    break
            else:
                locus_col[locus] = ci + 2
        data_rows, start_ridx = rows[2:], 3
    else:
        # Layout (b): the header's own column holds the value; row 2 is
        # already the first sample's data, not a sub-header.
        locus_col = {locus: ci for locus, ci in header_loci}
        data_rows, start_ridx = rows[1:], 2

    results = {}
    sample = None
    allele_idx = None
    # A filtered export (Excel autofilter, e.g. on a HELPER column) hides all but
    # one row per allele block for *display*, but every row is still real data.
    # The "reported" allele shown in the PDF ("hla") still comes only from the
    # first visible row of each block, same as before -- but "hla_full" now
    # keeps every row of the block (visible or hidden) as a list, since each
    # one is an allele call the typing software couldn't rule out, and the
    # RPL allele-detail workbook (build_allele_detail_workbook) lists all of
    # them, not just the one that was picked as "reported".
    hidden = {r for r, d in ws.row_dimensions.items() if d.hidden}
    seen = set()  # (sample, allele_idx) whose "reported" value is already filled

    for ridx, row in enumerate(data_rows, start=start_ridx):
        name = _clean_str(row[0]) if len(row) > 0 else ""
        if name and name != "nan":
            sample = name
            allele_idx = None
            results.setdefault(sample, {
                "hla": {l: [None, None] for l in locus_col},
                "hla_full": {l: [[], []] for l in locus_col},
                "remarks": "",
                "all_loci": True,
            })
        if sample is None:
            continue
        label = _clean_str(row[1]) if len(row) > 1 else ""
        m = re.search(r"(\d+)", label)
        if m:
            allele_idx = int(m.group(1)) - 1
        if allele_idx not in (0, 1):
            continue
        is_reported_row = (sample, allele_idx) not in seen and ridx not in hidden
        if is_reported_row:
            seen.add((sample, allele_idx))
        for locus, ci in locus_col.items():
            val = row[ci] if ci < len(row) else None
            if is_reported_row:
                results[sample]["hla"][locus][allele_idx] = _clean_xlsx_allele(val)
            full_val = _clean_xlsx_allele(val, ALLELE_DETAIL_MAX_FIELDS)
            if full_val:
                results[sample]["hla_full"][locus][allele_idx].append(full_val)

    for sample, entry in results.items():
        for alleles in entry["hla"].values():
            # A locus present on only one haplotype (e.g. DRB3/4/5) has no second
            # allele in the sheet -- show "-" there rather than duplicating.
            if alleles[0] and not alleles[1]:
                alleles[1] = "-"
            elif alleles[1] and not alleles[0]:
                alleles[0] = "-"
        for alleles in entry["hla_full"].values():
            if alleles[0] and not alleles[1]:
                alleles[1] = ["-"]
            elif alleles[1] and not alleles[0]:
                alleles[0] = ["-"]
        ids = {sample}
        m = _XLSX_SAMPLE_RE.match(sample)
        if m:
            ids.add(m.group(1))
            ids.add(_split_name_and_id(m.group(1))[1])
        entry["sample_ids"] = sorted(ids)
    return results


def parse_result_csv(filepath: str) -> dict:
    """Auto-detect and parse a standalone HLA Result file (xlsx table export, or CSV long-/wide-format)."""
    if filepath.lower().endswith((".xlsx", ".xlsm")):
        return _parse_allele_table_xlsx(filepath)
    with open(filepath, "r", encoding="utf-8-sig", errors="replace") as f:
        first_line = f.readline()
    # Wide-format is comma-delimited with a "SampleName" column (optionally preceded
    # by BarcodeId/Approve/Confirm columns). Long-format is semicolon-joined
    # "Sample name;Locus;Typing Result" with no such header. Matching on
    # "SampleName" alone (not requiring BarcodeId) also covers exports that
    # start straight at SampleName with no barcode column at all.
    if re.search(r"\bSampleName\b", first_line, re.IGNORECASE) and "," in first_line:
        return _parse_wide_format_result_csv(filepath)
    return _parse_long_format_result_csv(filepath)


def _lookup_result_entry(person: dict, id_to_result: dict) -> Optional[dict]:
    """
    Find this person's result-CSV entry, keyed primarily by Patient ID (PIN) —
    the identifier the lab actually tracks the sample under — falling back to
    Sample Number only if no PIN match is found (some Result CSVs still key
    their SampleName column off the raw numeric sample number instead of PIN).
    """
    norm_pin = _norm_sample_id(person.get("pin", ""))
    if norm_pin:
        entry = id_to_result.get(norm_pin)
        if entry:
            return entry
        # fall back to substring match in case Patient No is embedded
        # within a longer composite sample identifier
        entry = next((e for sid, e in id_to_result.items() if norm_pin in sid), None)
        if entry:
            return entry

    norm_sample = _norm_sample_id(person.get("sample_number", ""))
    if norm_sample:
        entry = id_to_result.get(norm_sample)
        if entry:
            return entry
        entry = next((e for sid, e in id_to_result.items() if norm_sample in sid), None)
        if entry:
            return entry

    return None


def _merge_result_into_person(person: dict, id_to_result: dict) -> bool:
    entry = _lookup_result_entry(person, id_to_result)
    if not entry:
        return False
    hla = entry.get("hla") or {}
    hla_full = entry.get("hla_full") or {}
    if entry.get("all_loci"):
        # xlsx table export carries all 11 loci -- add loci the person lacks too
        for locus, alleles in hla.items():
            person.setdefault("hla", {})[locus] = alleles
        for locus, alleles in hla_full.items():
            person.setdefault("hla_full", {})[locus] = alleles
    else:
        for locus in person.get("hla", {}).keys():
            if locus in hla:
                person["hla"][locus] = hla[locus]
            if locus in hla_full:
                person.setdefault("hla_full", {})[locus] = hla_full[locus]
    if entry.get("remarks"):
        person["remarks"] = entry["remarks"]
    return True


def parse_patient_and_result_csv(patient_filepath: str, result_filepath: str, nabl: bool = True) -> list:
    """
    Parse a Patient list (a flat "Patient Name"/"Patient No" CSV, or a full
    patient-donor Excel workbook — anything parse_excel() understands) and a
    separate Result CSV, cross-match them by Patient ID (PIN) against the Result
    CSV's sample name / barcode, and return only the cases that have a matched
    result (patient and/or donors), with HLA data merged in.
    """
    patient_cases = parse_excel(patient_filepath, nabl)
    if not patient_cases:
        return []

    result_lookup = parse_result_csv(result_filepath)

    id_to_result = {}
    for entry in result_lookup.values():
        for sid in entry.get("sample_ids", []):
            norm_sid = _norm_sample_id(sid)
            if norm_sid:
                id_to_result[norm_sid] = entry

    matched_cases = []
    for case in patient_cases:
        patient_matched = _merge_result_into_person(case["patient"], id_to_result)
        donor_matched = any(
            _merge_result_into_person(d, id_to_result) for d in case.get("donors", [])
        )
        if patient_matched or donor_matched:
            matched_cases.append(case)

    return matched_cases


def _detect_report_type(patient_row: pd.Series, donor_rows: list) -> str:
    diag = _clean_str(patient_row.get("diagnosis", "")).upper()
    patient_rel = _clean_str(patient_row.get("relationship", "")).lower()

    if "RPL" in diag or "RECURRENT" in diag or "MISCARRIAGE" in diag or "RIF" in diag:
        # rpl_couple's layout assumes a partner block; with no donor row at all
        # (a single-patient RPL/RIF case), route to single_rpl instead — that
        # builder is the one actually designed for a donor-less page 1, so the
        # couple layout doesn't render mostly blank/misaligned.
        return "rpl_couple" if donor_rows else "single_rpl"

    if donor_rows:
        donor_rels = [_clean_str(d.get("relationship", "")).lower() for d in donor_rows]
        is_couple = (
            patient_rel in ("wife", "husband")
            or any(r in ("wife", "husband") for r in donor_rels)
        )
        if is_couple:
            return "rpl_couple"
        return "transplant_donor"

    return "single_hla"



def _parse_match(val) -> str:
    s = _clean_str(val)
    if not s or s.lower() in ("nan", ""):
        return ""
    m = re.search(r"(\d+)\s+of\s+(\d+)", s, re.I)
    if m:
        matched, total = int(m.group(1)), int(m.group(2))
        pct = round(matched / total * 100) if total else 0
        qualifier = "at High Resolution" if "high resolution" in s.lower() else ""
        base = f"{matched} of {total} {qualifier}".strip()
        return f"{base} ({pct}%)"
    return s.strip()



def _build_gender_age(row) -> str:
    combined = _clean_str(row.get("gender / age", ""))
    if combined:
        return _sentence_case(combined)
    gender  = _sentence_case(row.get("gender", ""))
    raw_age = row.get("age", "")
    if isinstance(raw_age, (int, float)) and not pd.isna(raw_age):
        age = str(int(raw_age))
    else:
        age = _clean_str(raw_age)
    parts = [p for p in (gender, age) if p]
    return " / ".join(parts)



def _build_person(row: pd.Series, hla_lookup: dict, join_by: str) -> dict:
    # Match by Patient ID (PIN) first — that's the identifier the lab actually
    # tracks the sample under — falling back to Sample Number only if no PIN
    # match is found, regardless of which one `join_by` nominally favors. Some
    # embedded result sheets key their rows off the raw sample number instead
    # of the PIN, so both are tried rather than trusting `join_by` alone.
    pin_key    = _clean_str(row.get("pin", ""))
    sample_key = str(row.get("sample number", "")).strip().split(".")[0]

    key = None
    hla_data = {}
    for candidate in (pin_key, sample_key):
        if not candidate:
            continue
        if candidate in hla_lookup:
            key = candidate
            hla_data = hla_lookup[candidate]
            break
        norm = _norm_sample_id(candidate)
        match = next((k for k in hla_lookup if _norm_sample_id(k) == norm), None)
        if match:
            key = candidate
            hla_data = hla_lookup[match]
            break
    hla = hla_data.get("hla", {locus: [None, None] for locus in ["A", "B", "C", "DRB1", "DQB1", "DPB1"]})
    hla_full = hla_data.get("hla_full", {})
    remarks = hla_data.get("remarks", "")

    _insuff_re = re.compile(r"insufficient\s*data", re.IGNORECASE)
    _has_insufficient_hla = any(
        a and _insuff_re.search(str(a))
        for alleles in hla.values() for a in (alleles or [])
    )
    hla = {
        locus: [
            None if (a and _insuff_re.search(str(a))) else a
            for a in (alleles or [])
        ]
        for locus, alleles in hla.items()
    }
    # hla_full[locus] is [candidates_for_allele1, candidates_for_allele2] --
    # each a list of every allele the typing software couldn't rule out, not
    # a single value like hla -- so insufficient-data candidates are dropped
    # from each list rather than replaced with None.
    hla_full = {
        locus: [
            [c for c in (candidates or []) if not (c and _insuff_re.search(str(c)))]
            for candidates in (alleles or [])
        ]
        for locus, alleles in hla_full.items()
    }

    c_alleles = hla.get("C", [None, None])
    ct1 = c_supertype(c_alleles[0]) if c_alleles[0] else None
    ct2 = c_supertype(c_alleles[1]) if c_alleles[1] else None
    hla_c_type = ",".join(filter(None, [ct1, ct2])) if (ct1 or ct2) else ""

    excel_remarks = _clean_str(row.get("remarks/comments", ""))
    combined_remarks = excel_remarks

    return {
        "name":           _sentence_case(row.get("name", "")),
        "gender_age":     _build_gender_age(row),
        "diagnosis":      _sentence_case(row.get("diagnosis", "")),
        "referred_by":    _sentence_case(row.get("referred by", "")),
        "hospital_clinic":_sentence_case(row.get("hospital/clinic", "")),
        "specimen":       _sentence_case(row.get("specimen", "")),
        "relationship":   _sentence_case(row.get("relationship", "")),
        "remarks":        _sentence_case(combined_remarks),
        "hospital_mr_no": _clean_str(row.get("hospital mr no", "")),
        "pin":            _clean_str(row.get("pin", "")),
        "sample_number":  str(row.get("sample number", "")).strip().split(".")[0],
        "collection_date":_fmt_date(row.get("collection date")),
        "receipt_date":   _fmt_date(row.get("sample receipt date")),
        "report_date":    _fmt_date(row.get("report date")),
        "match":          _parse_match(row.get("match", "")),
        "hla":                   hla,
        "hla_full":              hla_full,
        "hla_c_type":            hla_c_type,
        "_join_key":             key or "",
        "_has_insufficient_hla": _has_insufficient_hla,
    }



def compute_rpl_reference(patient: dict, donor: dict) -> dict:
    loci = ["A", "B", "C", "DRB1", "DQB1", "DPB1"]
    p_alleles = set()
    d_alleles = set()
    for locus in loci:
        for a in (patient["hla"].get(locus) or []):
            if a:
                p_alleles.add((locus, a))
        for a in (donor["hla"].get(locus) or []):
            if a:
                d_alleles.add((locus, a))

    match_str = donor.get("match", "")
    m = re.search(r"(\d+)\s+of\s+(\d+)", match_str or "", re.I)
    if m:
        matched = int(m.group(1))
        total = int(m.group(2))
    else:
        # No usable "N of M" in the donor's Match field. Leave the match blank
        # rather than reporting a fabricated "0 of 12 (0%)" -- a genuine
        # 0 of 12 comes from the Match field saying so.
        matched = total = None

    pct = round(matched / total * 100) if total else None

    class2_p = set()
    class2_d = set()
    for locus in ["DRB1", "DQB1"]:
        for a in (patient["hla"].get(locus) or []):
            if a:
                class2_p.add((locus, a))
        for a in (donor["hla"].get(locus) or []):
            if a:
                class2_d.add((locus, a))
    class2_shared = len(class2_p & class2_d)
    class2_total = max(len(class2_p | class2_d), 1)
    class2_pct = round(class2_shared / 4 * 100)

    return {
        "match_str":    f"{matched} of {total}" if m else "",
        "match_pct":    f"{pct}%" if m else "",
        "class2_pct":   f"{class2_pct}%",
        "hla_sharing_rif": ">50%",
        "hla_c_patient": patient.get("hla_c_type", ""),
        "hla_c_donor":   donor.get("hla_c_type", ""),
    }


RPL_ALLELE_DETAIL_LOCI = ["A", "B", "C", "DRB1", "DQB1", "DPB1"]


def _allele_candidates(person: dict, locus: str, allele_idx: int) -> list:
    """
    Every allele call the typing software could not rule out for one locus /
    one allele position (full, up to 4-field resolution) -- not just the one
    row picked as "reported". Falls back to the single reported value (from
    "hla") for a source that never captured the ambiguity list.
    """
    full_pair = (person.get("hla_full") or {}).get(locus) or [[], []]
    candidates = full_pair[allele_idx] if allele_idx < len(full_pair) else []
    if candidates:
        return candidates
    pair = (person.get("hla") or {}).get(locus) or [None, None]
    val = pair[allele_idx] if allele_idx < len(pair) else None
    return [val] if val else []


def build_allele_detail_workbook(patient: dict, donor: Optional[dict] = None) -> bytes:
    """
    Build the RPL "allele details" workbook: for each of the 6 loci the RPL
    report shows (truncated to 3 fields, one value per allele position), this
    lists every allele call the typing software could not rule out for that
    position, at full (up to 4-field) resolution -- not just the single one
    picked as "reported" in the PDF. Returns the .xlsx file content as bytes.
    """
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Allele Detail"

    people = [("Patient", patient)]
    if donor:
        people.append(("Partner / Donor", donor))

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="1F497D")
    section_font = Font(bold=True, color="1F497D")
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin = Side(style="thin", color="B0B0B0")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    n_cols = len(RPL_ALLELE_DETAIL_LOCI) + 1
    row = 1

    def _header_cell(r, c, value):
        cell = ws.cell(row=r, column=c, value=value)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center
        cell.border = border
        return cell

    for label, person in people:
        title = f"{label}: {person.get('name', '')}"
        pin = person.get("pin", "")
        if pin:
            title += f"  (PIN: {pin})"
        ws.cell(row=row, column=1, value=title).font = Font(bold=True, size=12)
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=n_cols)
        row += 1

        for allele_idx, section_title in enumerate(
            ["Allele 1 — all possible alleles", "Allele 2 — all possible alleles"]
        ):
            ws.cell(row=row, column=1, value=section_title).font = section_font
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=n_cols)
            row += 1

            _header_cell(row, 1, "#")
            for ci, locus in enumerate(RPL_ALLELE_DETAIL_LOCI, start=2):
                _header_cell(row, ci, f"HLA-{locus}*")
            row += 1

            per_locus = {
                locus: _allele_candidates(person, locus, allele_idx)
                for locus in RPL_ALLELE_DETAIL_LOCI
            }
            max_len = max((len(v) for v in per_locus.values()), default=0)
            if max_len == 0:
                c = ws.cell(row=row, column=1, value="-")
                c.alignment = center
                c.border = border
                row += 1
            else:
                for ri in range(max_len):
                    c = ws.cell(row=row, column=1, value=ri + 1)
                    c.alignment = center
                    c.border = border
                    for ci, locus in enumerate(RPL_ALLELE_DETAIL_LOCI, start=2):
                        candidates = per_locus[locus]
                        val = candidates[ri] if ri < len(candidates) else ""
                        c = ws.cell(row=row, column=ci, value=val)
                        c.alignment = center
                        c.border = border
                    row += 1
            row += 1  # blank row between the Allele 1 / Allele 2 sections

        row += 1  # blank row between people

    ws.column_dimensions["A"].width = 6
    for ci in range(2, n_cols + 1):
        ws.column_dimensions[get_column_letter(ci)].width = 20

    import io
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()



def _parse_cdc_result(val: str) -> str:
    s = _clean_str(val)
    if not s or s.lower() in ("nan", ""):
        return "Negative"
    m = re.match(r"([A-Za-z\s]+)", s.strip())
    return m.group(1).strip() if m else s


def _parse_dtt_val(val: str) -> str:
    s = _clean_str(val)
    m = re.search(r"\(([^)]+)\)", s)
    if m:
        inner = m.group(1).strip()
        return inner if inner.endswith("cells") else inner + " cells"
    return "<10% Dead cells"


def _iter_sheet_frames(filepath: str):
    if filepath.lower().endswith(".csv"):
        try:
            yield pd.read_csv(filepath, header=None)
        except Exception:
            pass
        return
    for sh in pd.ExcelFile(filepath).sheet_names:
        try:
            yield pd.read_excel(filepath, sheet_name=sh, header=None)
        except Exception:
            continue


def _read_crossmatch_sheet(filepath: str):
    for df in _iter_sheet_frames(filepath):
        if not df.empty and _lx_find_header(df, 2, "patient name") is not None:
            return df
    if not filepath.lower().endswith(".csv"):
        with pd.ExcelFile(filepath) as xls:
            if "Sheet2" in xls.sheet_names:
                return pd.read_excel(filepath, sheet_name="Sheet2", header=None)
    return None


def parse_cdc_excel(filepath: str, nabl: bool = True) -> list:
    df = _read_crossmatch_sheet(filepath)
    if df is None:
        return []

    header_row = None
    for i, row in df.iterrows():
        cell = str(row.iloc[2]).strip().lower()
        if "patient name" in cell:
            header_row = i
            break
    if header_row is None:
        return []

    def _rv(row, col):
        if row is None or col >= len(row):
            return ""
        return _clean_str(row.iloc[col])

    def _rd(row, col):
        if row is None or col >= len(row):
            return ""
        return _fmt_date(row.iloc[col])

    def _ga(row):
        gender = _sentence_case(_rv(row, 6))
        raw_age = row.iloc[5] if 5 < len(row) else ""
        if isinstance(raw_age, (int, float)) and not pd.isna(raw_age):
            age = str(int(raw_age))
        else:
            age = _clean_str(raw_age)
        return " / ".join(p for p in (gender, age) if p)

    cases = []
    current_patient = None
    current_donor   = None

    def _flush():
        nonlocal current_patient, current_donor
        if current_patient is None:
            return
        t_raw = _rv(current_patient, 17)
        b_raw = _rv(current_patient, 18)

        patient = {
            "name":            _sentence_case(_rv(current_patient, 2)),
            "gender_age":      _ga(current_patient),
            "pin":             _rv(current_patient, 7),
            "sample_number":   _rv(current_patient, 8),
            "diagnosis":       _sentence_case(_rv(current_patient, 9)) or "NA",
            "hospital_clinic": _sentence_case(_rv(current_patient, 11)),
            "sample_type":     _rv(current_patient, 10) or "Serum",
            "collection_date": _rd(current_patient, 12),
            "receipt_date":    _rd(current_patient, 13),
            "report_date":     _rd(current_patient, 14),
            "photo_bytes":     None,
            "hla": {}, "hla_c_type": "",
            "_join_key": _rv(current_patient, 8),
            "_has_insufficient_hla": False,
        }

        donor = {}
        if current_donor is not None:
            donor = {
                "name":            _sentence_case(_rv(current_donor, 2)),
                "gender_age":      _ga(current_donor),
                "pin":             _rv(current_donor, 7) or "NA",
                "sample_number":   _rv(current_donor, 8) or "NA",
                "relationship":    _sentence_case(_rv(current_donor, 4)),
                "sample_type":     _rv(current_donor, 10) or "Sodium Heparin Whole Blood",
                "collection_date": _rd(current_donor, 12),
                "receipt_date":    _rd(current_donor, 13),
                "report_date":     _rd(current_donor, 14),
                "photo_bytes":     None,
                "hla": {}, "hla_c_type": "",
                "_join_key": "", "_has_insufficient_hla": False,
            }

        dtt_t = _parse_dtt_val(t_raw)
        dtt_b = _parse_dtt_val(b_raw)

        cases.append({
            "report_type":     "cdc_crossmatch",
            "nabl":            nabl,
            "with_logo":       True,
            "signature_stamp": False,
            "methodology":     "", "imgt_release": "",
            "coverage":        "", "typing_status": "Complete",
            "reviewer":        "",
            "patient":         patient,
            "donors":          [donor] if donor else [],
            "rpl_reference":   {},
            "cdc_results": {
                "t_cell":        _parse_cdc_result(t_raw),
                "b_cell":        _parse_cdc_result(b_raw),
                "t_with_dtt":    dtt_t,
                "t_without_dtt": dtt_t,
                "b_with_dtt":    dtt_b,
                "b_without_dtt": dtt_b,
            },
        })
        current_patient = None
        current_donor   = None

    for i in range(header_row + 1, len(df)):
        row  = df.iloc[i]
        name = _clean_str(row.iloc[2])
        role = _clean_str(row.iloc[3]).lower().strip()
        if not name:
            continue
        if role.startswith("pati"):
            _flush()
            current_patient = row
            current_donor   = None
        elif "donor" in role and current_patient is not None:
            current_donor = row

    _flush()
    return cases



def parse_flow_excel(filepath: str, nabl: bool = True) -> list:
    df = _read_crossmatch_sheet(filepath)
    if df is None:
        return []

    header_row = None
    for i, row in df.iterrows():
        if "patient name" in str(row.iloc[2]).strip().lower():
            header_row = i
            break
    if header_row is None:
        return []

    def _rv(row, col):
        return _clean_str(row.iloc[col]) if col < len(row) else ""

    def _rd(row, col):
        return _fmt_date(row.iloc[col]) if col < len(row) else ""

    def _ga(row):
        gender = _sentence_case(_rv(row, 6))
        raw_age = row.iloc[5] if 5 < len(row) else ""
        age = str(int(raw_age)) if isinstance(raw_age, (int, float)) and not pd.isna(raw_age) \
              else _clean_str(raw_age)
        return " / ".join(p for p in (gender, age) if p)

    cases = []
    cur_pat = None
    cur_don = None

    def _flush():
        nonlocal cur_pat, cur_don
        if cur_pat is None:
            return
        patient = {
            "name":            _sentence_case(_rv(cur_pat, 2)),
            "gender_age":      _ga(cur_pat),
            "pin":             _rv(cur_pat, 7),
            "sample_number":   _rv(cur_pat, 8),
            "diagnosis":       _sentence_case(_rv(cur_pat, 9)) or "NA",
            "hospital_clinic": _sentence_case(_rv(cur_pat, 11)),
            "sample_type":     _rv(cur_pat, 10) or "Serum",
            "collection_date": _rd(cur_pat, 12),
            "receipt_date":    _rd(cur_pat, 13),
            "report_date":     _rd(cur_pat, 14),
            "remarks": "", "comments": "",
            "photo_bytes": None,
            "hla": {}, "hla_c_type": "",
            "_join_key": _rv(cur_pat, 8), "_has_insufficient_hla": False,
        }
        donor = {}
        if cur_don is not None:
            donor = {
                "name":            _sentence_case(_rv(cur_don, 2)),
                "gender_age":      _ga(cur_don),
                "pin":             _rv(cur_don, 7) or "NA",
                "sample_number":   _rv(cur_don, 8) or "NA",
                "relationship":    _sentence_case(_rv(cur_don, 4)),
                "sample_type":     _rv(cur_don, 10) or "Sodium Heparin Whole Blood",
                "collection_date": _rd(cur_don, 12),
                "receipt_date":    _rd(cur_don, 13),
                "report_date":     _rd(cur_don, 14),
                "photo_bytes": None,
                "hla": {}, "hla_c_type": "",
                "_join_key": "", "_has_insufficient_hla": False,
            }
        cases.append({
            "report_type":     "flow_crossmatch",
            "nabl":            nabl,
            "with_logo":       True,
            "signature_stamp": False,
            "methodology": "", "imgt_release": "",
            "coverage":    "", "typing_status": "Complete",
            "reviewer":    "",
            "patient":     patient,
            "donors":      [donor] if donor else [],
            "rpl_reference": {},
            "flow_results": {
                "t_antibody":       _rv(cur_pat, 17) or "T-CELLS (CD3)",
                "t_mcs":            _rv(cur_pat, 18) or "<45",
                "t_interpretation": _sentence_case(_rv(cur_pat, 19)) or "Negative",
                "b_antibody":       _rv(cur_don, 17) if cur_don is not None else "B-CELLS (CD19)",
                "b_mcs":            _rv(cur_don, 18) if cur_don is not None else "<86",
                "b_interpretation": _sentence_case(_rv(cur_don, 19)) if cur_don is not None else "Negative",
            },
        })
        cur_pat = None
        cur_don = None

    for i in range(header_row + 1, len(df)):
        row  = df.iloc[i]
        name = _clean_str(row.iloc[2])
        role = _clean_str(row.iloc[3]).lower().strip()
        if not name:
            continue
        if role.startswith("pati"):
            _flush()
            cur_pat = row
            cur_don = None
        elif "donor" in role and cur_pat is not None:
            cur_don = row

    _flush()
    return cases



def parse_dsa_excel(filepath: str, nabl: bool = True) -> list:
    df = _read_crossmatch_sheet(filepath)
    if df is None:
        return []

    header_row = None
    for i, row in df.iterrows():
        cell = str(row.iloc[2]).strip().lower()
        if "patient name" in cell:
            header_row = i
            break
    if header_row is None:
        return []

    def _rv(row, col):
        if row is None or col >= len(row): return ""
        return _clean_str(row.iloc[col])

    def _rd(row, col):
        if row is None or col >= len(row): return ""
        return _fmt_date(row.iloc[col])

    def _ga(row):
        gender = _sentence_case(_rv(row, 6))
        raw_age = row.iloc[5] if 5 < len(row) else ""
        if isinstance(raw_age, (int, float)) and not pd.isna(raw_age):
            age = str(int(raw_age))
        else:
            age = _clean_str(raw_age)
        return " / ".join(p for p in (gender, age) if p)

    cases = []
    current_patient = None
    current_donor   = None

    def _flush():
        nonlocal current_patient, current_donor
        if current_patient is None:
            return

        c1_result  = _rv(current_patient, 18).strip() or "Negative"
        c1_mfi     = _rv(current_patient, 19)
        c1_cutoff  = _rv(current_patient, 20) or ">1000"
        c2_result  = _rv(current_donor,   18).strip() or "Negative" if current_donor is not None else "Negative"
        c2_mfi     = _rv(current_donor,   19) if current_donor is not None else ""
        c2_cutoff  = _rv(current_donor,   20) or ">1000" if current_donor is not None else ">1000"

        patient = {
            "name":            _sentence_case(_rv(current_patient, 2)),
            "gender_age":      _ga(current_patient),
            "pin":             _rv(current_patient, 7),
            "sample_number":   _rv(current_patient, 8),
            "diagnosis":       _sentence_case(_rv(current_patient, 9)) or "NA",
            "hospital_clinic": _sentence_case(_rv(current_patient, 11)),
            "sample_type":     _rv(current_patient, 10) or "Serum",
            "collection_date": _rd(current_patient, 12),
            "receipt_date":    _rd(current_patient, 13),
            "report_date":     _rd(current_patient, 14),
            "photo_bytes":     None,
            "hla": {}, "hla_c_type": "",
            "_join_key": _rv(current_patient, 8),
            "_has_insufficient_hla": False,
        }

        donor = {}
        if current_donor is not None:
            donor = {
                "name":            _sentence_case(_rv(current_donor, 2)),
                "gender_age":      _ga(current_donor),
                "pin":             _rv(current_donor, 7) or "NA",
                "sample_number":   _rv(current_donor, 8) or "NA",
                "relationship":    _sentence_case(_rv(current_donor, 4)),
                "sample_type":     _rv(current_donor, 10) or "ACD Tube",
                "collection_date": _rd(current_donor, 12),
                "receipt_date":    _rd(current_donor, 13),
                "report_date":     _rd(current_donor, 14),
                "photo_bytes":     None,
                "hla": {}, "hla_c_type": "",
                "_join_key": "", "_has_insufficient_hla": False,
            }

        cases.append({
            "report_type":     "dsa_crossmatch",
            "nabl":            nabl,
            "with_logo":       True,
            "signature_stamp": False,
            "methodology":     "", "imgt_release": "",
            "coverage":        "", "typing_status": "Complete",
            "reviewer":        "",
            "patient":         patient,
            "donors":          [donor] if donor else [],
            "rpl_reference":   {},
            "dsa_results": {
                "class1_result":  c1_result,
                "class1_mfi":     c1_mfi,
                "class1_cutoff":  c1_cutoff,
                "class2_result":  c2_result,
                "class2_mfi":     c2_mfi,
                "class2_cutoff":  c2_cutoff,
            },
        })
        current_patient = None
        current_donor   = None

    for i in range(header_row + 1, len(df)):
        row  = df.iloc[i]
        name = _clean_str(row.iloc[2])
        role = _clean_str(row.iloc[3]).lower().strip()
        if not name:
            continue
        if role.startswith("pati"):
            _flush()
            current_patient = row
            current_donor   = None
        elif "donor" in role and current_patient is not None:
            current_donor = row

    _flush()
    return cases



def _lx_find_header(df, col, text):
    target = text.lower().replace(" ", "")
    for i in range(min(len(df), 30)):
        if col < df.shape[1]:
            cell = _clean_str(df.iloc[i, col]).lower().replace(" ", "")
            if cell == target:
                return i
    return None


def _lx_result_lookup(df) -> dict:
    hdr = _lx_find_header(df, 0, "samplename")
    if hdr is None:
        return {}
    headers = [_clean_str(df.iloc[hdr, c]) for c in range(df.shape[1])]

    is_format2 = any(re.match(r"^[A-Za-z0-9]+\s*/\s*[12]$", h) for h in headers)

    lookup: dict = {}
    if is_format2:
        col_map = {}
        for c, h in enumerate(headers):
            m = re.match(r"^([A-Za-z0-9]+)\s*/\s*([12])$", h)
            if m:
                col_map[c] = (m.group(1).upper(), int(m.group(2)) - 1)
        for i in range(hdr + 1, len(df)):
            sn = _clean_str(df.iloc[i, 0])
            if not sn:
                continue
            person = {}
            for c, (locus, slot) in col_map.items():
                person.setdefault(locus, ["", ""])[slot] = _clean_str(df.iloc[i, c])
            lookup[sn] = person
    else:
        loci_cols = {}
        for c in range(2, df.shape[1]):
            key = headers[c].upper().replace("HLA-", "").replace("*", "").strip()
            if key:
                loci_cols[c] = key
        cur = None
        for i in range(hdr + 1, len(df)):
            sn = _clean_str(df.iloc[i, 0])
            if sn:
                cur = sn
                lookup.setdefault(cur, {})
            if cur is None:
                continue
            for c, key in loci_cols.items():
                val = _clean_str(df.iloc[i, c])
                if val:
                    lookup[cur].setdefault(key, []).append(val)
    return lookup


def parse_luminex_excel(filepath: str, nabl: bool = True) -> list:
    demo_df    = None
    hla_lookup: dict = {}
    for df in _iter_sheet_frames(filepath):
        if df.empty:
            continue
        if demo_df is None and _lx_find_header(df, 2, "patient name") is not None:
            demo_df = df
        elif _lx_find_header(df, 0, "samplename") is not None:
            hla_lookup.update(_lx_result_lookup(df))

    if demo_df is None:
        return []

    df = demo_df
    header_row = _lx_find_header(df, 2, "patient name")

    def _rv(row, col):
        if row is None or col >= len(row): return ""
        return _clean_str(row.iloc[col])

    def _rd(row, col):
        if row is None or col >= len(row): return ""
        return _fmt_date(row.iloc[col])

    def _ga(row):
        gender = _sentence_case(_rv(row, 6))
        raw_age = row.iloc[5] if 5 < len(row) else ""
        if isinstance(raw_age, (int, float)) and not pd.isna(raw_age):
            age = str(int(raw_age))
        else:
            age = _clean_str(raw_age)
        return " / ".join(p for p in (gender, age) if p)

    def _person(row):
        pin = _rv(row, 7)
        return {
            "name":            _sentence_case(_rv(row, 2)),
            "gender_age":      _ga(row),
            "pin":             pin or "NA",
            "sample_number":   _rv(row, 8) or "NA",
            "relation":        _sentence_case(_rv(row, 4)),
            "diagnosis":       _sentence_case(_rv(row, 9)) or "NA",
            "hospital_clinic": _sentence_case(_rv(row, 11)),
            "sample_type":     _rv(row, 10) or "EDTA Blood",
            "collection_date": _rd(row, 12),
            "receipt_date":    _rd(row, 13),
            "report_date":     _rd(row, 14),
            "photo_bytes":     None,
            "hla":             hla_lookup.get(pin, {}),
            "hla_c_type":      "",
            "_join_key":       pin,
            "_has_insufficient_hla": False,
        }

    cases = []
    current_patient = None
    current_donors  = []

    def _flush():
        nonlocal current_patient, current_donors
        if current_patient is None:
            return
        cases.append({
            "report_type":     "luminex_typing",
            "nabl":            nabl,
            "with_logo":       True,
            "signature_stamp": False,
            "methodology":     "", "imgt_release": "",
            "coverage":        "", "typing_status": "Complete",
            "reviewer":        "",
            "patient":         _person(current_patient),
            "donors":          [_person(d) for d in current_donors],
            "rpl_reference":   {},
            "luminex_interpretation": "",
            "luminex_pat_photo": None,
            "luminex_don_photo": None,
        })
        current_patient = None
        current_donors  = []

    for i in range(header_row + 1, len(df)):
        row  = df.iloc[i]
        name = _clean_str(row.iloc[2]) if 2 < len(row) else ""
        role = (_clean_str(row.iloc[3]) if 3 < len(row) else "").lower().strip()
        if not name:
            continue
        if role.startswith("pati"):
            _flush()
            current_patient = row
            current_donors  = []
        elif "donor" in role and current_patient is not None:
            current_donors.append(row)

    _flush()
    return cases


def _normalize_age_token(age: str) -> str:
    s = _clean_str(age)
    if not s:
        return s
    m = re.search(r'(\d+)\s*y', s, re.I)
    if m:
        n = int(m.group(1))
        return f"{n} {'Year' if n == 1 else 'Years'}"
    m = re.search(r'(\d+)\s*m', s, re.I)
    if m:
        n = int(m.group(1))
        return f"{n} {'Month' if n == 1 else 'Months'}"
    m = re.search(r'\d+', s)
    if m:
        n = int(m.group())
        return f"{n} {'Year' if n == 1 else 'Years'}"
    return s


def parse_pra_excel(filepath: str, nabl: bool = True) -> list:
    fname_upper = os.path.basename(filepath).upper()
    is_class2 = any(tok in fname_upper for tok in ("PRA II", "PRA2", "PRA_2",
                                                   "CLASS II", "CLASS2", "CLASS_2"))
    rtype = "pra_class2" if is_class2 else "pra_class1"
    cls   = "II" if is_class2 else "I"

    df = header_row = None
    for cand in _iter_sheet_frames(filepath):
        for i, row in cand.iterrows():
            if any(isinstance(v, str) and v.strip().lower().startswith("patient")
                   for v in row):
                df, header_row = cand, i
                break
        if header_row is not None:
            break
    if df is None or header_row is None:
        return []

    col = {}
    for c, v in enumerate(df.iloc[header_row]):
        if isinstance(v, str):
            col[_norm_col(v)] = c

    def _ci(*names):
        for n in names:
            if n in col:
                return col[n]
        return None

    c_name   = _ci("patient", "patient name")
    c_ga     = _ci("gender/age", "gender / age", "gender age")
    c_pin    = _ci("pin")
    c_sample = _ci("sample number")
    c_spec   = _ci("specimen", "sample type")
    c_hosp   = _ci("hospital/clinic", "hospital / clinic")
    c_coll   = _ci("sample collection date", "date of collection", "collection date")
    c_recv   = _ci("sample receipt date", "receipt date")
    c_rep    = _ci("report date")
    c_pct    = _ci("percentage", "pra percentage", "pra %", "% pra", "pra")

    def _rv(row, c):
        return _clean_str(row.iloc[c]) if c is not None and c < len(row) else ""

    def _rd(row, c):
        return _fmt_date(row.iloc[c]) if c is not None and c < len(row) else ""

    def _rpct(row, c):
        if c is None or c >= len(row):
            return ""
        raw = row.iloc[c]
        if raw is None or (isinstance(raw, float) and pd.isna(raw)):
            return ""
        s = _clean_str(raw).replace("%", "").strip()
        if not s:
            return ""
        try:
            v = float(s)
        except ValueError:
            return s
        if 0 < v <= 1:
            v *= 100
        return str(int(round(v))) if abs(v - round(v)) < 1e-9 else f"{v:g}"

    cases = []
    for i in range(header_row + 1, len(df)):
        row  = df.iloc[i]
        name = _sentence_case(_rv(row, c_name))
        if not name:
            continue
        gender, age = "", ""
        ga = _rv(row, c_ga)
        if ga:
            parts = re.split(r"[/\\]", ga, maxsplit=1)
            gender = _sentence_case(parts[0])
            age    = _normalize_age_token(parts[1]) if len(parts) > 1 else ""
        patient = {
            "name":            name,
            "gender":          gender,
            "age":             age,
            "specimen":        _rv(row, c_spec) or "Serum",
            "hospital_clinic": _sentence_case(_rv(row, c_hosp)),
            "pin":             _rv(row, c_pin),
            "sample_number":   _rv(row, c_sample),
            "collection_date": _rd(row, c_coll),
            "receipt_date":    _rd(row, c_recv),
            "report_date":     _rd(row, c_rep),
            "hla": {}, "hla_c_type": "",
            "_join_key": _rv(row, c_pin),
            "_has_insufficient_hla": False,
        }
        cases.append({
            "report_type":     rtype,
            "nabl":            nabl,
            "with_logo":       True,
            "signature_stamp": False,
            "methodology":     "", "imgt_release": "",
            "coverage":        "", "typing_status": "Complete",
            "reviewer":        "",
            "patient":         patient,
            "donors":          [],
            "rpl_reference":   {},
            "pra_class":       cls,
            "pra_percentage":  _rpct(row, c_pct),
            "pra_result":      "",
        })
    return cases


def parse_kir_excel(filepath: str, nabl: bool = True) -> list:
    df = header_row = None
    for cand in _iter_sheet_frames(filepath):
        for i, row in cand.iterrows():
            if any(isinstance(v, str) and v.strip().lower().startswith("patient")
                   for v in row):
                df, header_row = cand, i
                break
        if header_row is not None:
            break
    if df is None or header_row is None:
        return []

    col = {}
    for c, v in enumerate(df.iloc[header_row]):
        if isinstance(v, str):
            col[_norm_col(v)] = c

    def _ci(*names):
        for n in names:
            if n in col:
                return col[n]
        return None

    c_name   = _ci("patient", "patient name")
    c_ga     = _ci("gender / age", "gender/age", "gender age")
    c_mr     = _ci("hospital mr no", "hospital mr no.", "mr no")
    c_spec   = _ci("specimen", "sample type")
    c_hosp   = _ci("hospital/clinic", "hospital / clinic")
    c_pin    = _ci("pin")
    c_sample = _ci("sample number")
    c_coll   = _ci("sample collection date", "date of collection", "collection date")
    c_recv   = _ci("sample receipt date", "receipt date")
    c_rep    = _ci("report date")

    def _rv(row, c):
        return _clean_str(row.iloc[c]) if c is not None and c < len(row) else ""

    def _rd(row, c):
        return _fmt_date(row.iloc[c]) if c is not None and c < len(row) else ""

    cases = []
    for i in range(header_row + 1, len(df)):
        row  = df.iloc[i]
        name = _sentence_case(_rv(row, c_name))
        if not name:
            continue
        patient = {
            "name":            name,
            "gender_age":      _rv(row, c_ga),
            "hospital_mr_no":  _rv(row, c_mr) or "NA",
            "specimen":        _rv(row, c_spec) or "Blood EDTA",
            "hospital_clinic": _sentence_case(_rv(row, c_hosp)),
            "pin":             _rv(row, c_pin),
            "sample_number":   _rv(row, c_sample),
            "collection_date": _rd(row, c_coll),
            "receipt_date":    _rd(row, c_recv),
            "report_date":     _rd(row, c_rep),
            "hla": {}, "hla_c_type": "",
            "_join_key": _rv(row, c_pin),
            "_has_insufficient_hla": False,
        }
        cases.append({
            "report_type":     "kir_genotyping",
            "nabl":            nabl,
            "with_logo":       True,
            "signature_stamp": False,
            "methodology":     "", "imgt_release": "",
            "coverage":        "", "typing_status": "Complete",
            "reviewer":        "",
            "patient":         patient,
            "donors":          [],
            "rpl_reference":   {},
            "kir_genes":             {},
            "kir_genotype_override": "Auto",
            "kir_interpretation":    "",
        })
    return cases



def _plc_getv(row, keys, default: str = "") -> str:
    for k in keys:
        v = _clean_str(row.get(k, ""))
        if v:
            return v
    return default


def _parse_patient_list_csv(filepath: str, nabl: bool = True) -> list:
    try:
        df = pd.read_csv(filepath)
    except Exception:
        return []
    df.columns = [_norm_col(c) for c in df.columns]
    if "patient name" not in df.columns or "patient no" not in df.columns:
        return []

    cases = []
    for _, row in df.iterrows():
        name = _clean_str(row.get("patient name", ""))
        if not name:
            continue
        patient_dict = {
            "name":            _sentence_case(name),
            "gender_age":      _build_gender_age(row),
            "diagnosis":       _plc_getv(row, ["diagnosis", "indication", "clinical diagnosis"]),
            "referred_by":     _plc_getv(row, ["referred by", "referring clinician", "referring doctor", "ref doctor", "doctor"]),
            "hospital_clinic": _plc_getv(row, ["hospital/clinic", "hospital clinic", "hospital/clinic name", "hospital", "clinic"]),
            "specimen":        _plc_getv(row, ["specimen", "specimen type", "sample type"]),
            "relationship":    _plc_getv(row, ["relationship", "relation"]),
            "remarks":         _plc_getv(row, ["remarks", "comment", "comments"]),
            "hospital_mr_no":  _plc_getv(row, ["hospital mr no", "hospital mrn", "mr no", "mrn"]),
            "pin":             _clean_str(row.get("patient no", "")),
            "sample_number":   _plc_getv(row, ["sample number", "sample no", "lab number", "lab no", "barcode"]),
            "collection_date": _fmt_date(_plc_getv(row, ["collection date", "sample collection date"])),
            "receipt_date":    _fmt_date(row.get("sample receipt date", "")),
            "report_date":     _fmt_date(_plc_getv(row, ["report date"])),
            "match":           "",
            "hla":                   {locus: [None, None] for locus in ["A", "B", "C", "DRB1", "DQB1", "DPB1"]},
            "hla_c_type":            "",
            "_join_key":             "",
            "_has_insufficient_hla": False,
        }
        cases.append({
            "report_type":     "single_hla",
            "nabl":            nabl,
            "with_logo":       True,
            "signature_stamp": False,
            "methodology":     "",
            "imgt_release":    "",
            "coverage":        "",
            "typing_status":   "Complete",
            "reviewer":        "",
            "patient":         patient_dict,
            "donors":          [],
            "rpl_reference":   {},
        })
    return cases


_CONTROL_SAMPLE_RE = re.compile(r"(^|_)(NTC|PTC|NC|PC|NEG|POS)(_|$)|_PTC|_NTC", re.IGNORECASE)


def _parse_allele_table_cases(filepath: str, nabl: bool = True) -> list:
    """
    The "Table export" result workbook is self-contained: each sample name
    (e.g. "FBA72819_pass_BORRA_CHIRANJEEVI_<hash>...") carries the patient name,
    and the alleles cover all 11 loci. Build one single_hla case per sample;
    controls (NTC/PTC) and samples with no alleles at all are skipped.
    """
    if not filepath.lower().endswith((".xlsx", ".xlsm")):
        return []
    try:
        results = _parse_allele_table_xlsx(filepath)
    except Exception:
        return []
    cases = []
    for sample, entry in results.items():
        hla = entry["hla"]
        if not any(a for alleles in hla.values() for a in alleles):
            continue
        m = _XLSX_SAMPLE_RE.match(sample)
        short = m.group(1) if m else sample
        if _CONTROL_SAMPLE_RE.search(short):
            continue
        name, pin = _split_name_and_id(short)
        ct1 = c_supertype(hla["C"][0]) if hla.get("C") and hla["C"][0] else None
        ct2 = c_supertype(hla["C"][1]) if hla.get("C") and hla["C"][1] else None
        patient = {
            "name": name.replace("_", " ").title(),
            "gender_age": "", "diagnosis": "", "referred_by": "", "hospital_clinic": "",
            "specimen": "", "relationship": "", "remarks": "", "hospital_mr_no": "",
            "pin": pin, "sample_number": "", "collection_date": "", "receipt_date": "",
            "report_date": "", "match": "",
            "hla": hla,
            "hla_full": entry.get("hla_full", {}),
            "hla_c_type": ",".join(filter(None, [ct1, ct2])),
            "_join_key": short,
            "_has_insufficient_hla": False,
        }
        cases.append({
            "report_type": "single_hla", "nabl": nabl, "with_logo": True,
            "signature_stamp": False, "methodology": "", "imgt_release": "",
            "coverage": "", "typing_status": "Complete", "reviewer": "",
            "patient": patient, "donors": [], "rpl_reference": {},
        })
    return cases


def parse_excel(filepath: str, nabl: bool = True) -> list:
    table_cases = _parse_allele_table_cases(filepath, nabl)
    if table_cases:
        return table_cases
    is_csv = filepath.lower().endswith(".csv")
    if is_csv:
        patient_list_cases = _parse_patient_list_csv(filepath, nabl)
        if patient_list_cases:
            return patient_list_cases
    xl_sheets = [] if is_csv else pd.ExcelFile(filepath).sheet_names
    if "patient-donor detail" not in xl_sheets:
        fname_upper = os.path.basename(filepath).upper()

        if "LUMINEX" in fname_upper:
            return parse_luminex_excel(filepath, nabl)
        if "KIR" in fname_upper:
            return parse_kir_excel(filepath, nabl)
        if "PRA" in fname_upper:
            return parse_pra_excel(filepath, nabl)
        if "DSA" in fname_upper:
            return parse_dsa_excel(filepath, nabl)
        if "FLOW" in fname_upper and "CDC" not in fname_upper:
            return parse_flow_excel(filepath, nabl)
        if "CDC" in fname_upper:
            return parse_cdc_excel(filepath, nabl)

        for sh in xl_sheets:
            try:
                df_sh = pd.read_excel(filepath, sheet_name=sh, header=None, nrows=30)
            except Exception:
                continue
            if not df_sh.empty and _lx_find_header(df_sh, 0, "samplename") is not None:
                return parse_luminex_excel(filepath, nabl)

        demo_df = _read_crossmatch_sheet(filepath)
        sheet_text = ""
        if demo_df is not None:
            sheet_text = " ".join(
                str(v).lower()
                for v in demo_df.head(20).values.flatten()
                if v is not None and str(v) != "nan"
            )

        if "donor specific" in sheet_text or " dsa " in sheet_text:
            return parse_dsa_excel(filepath, nabl)
        if "flow cytometry" in sheet_text or "flow cross" in sheet_text:
            return parse_flow_excel(filepath, nabl)
        return parse_cdc_excel(filepath, nabl)
    fname_upper = filepath.upper()
    is_miniseq = "MINISEQ" in fname_upper
    join_by = "pin" if is_miniseq else "sample_number"

    df_pd = pd.read_excel(filepath, sheet_name="patient-donor detail", header=0)
    df_pd.columns = [_norm_col(c) for c in df_pd.columns]

    if is_miniseq:
        df_res = pd.read_excel(filepath, sheet_name="result data", header=None)
        hla_lookup = _parse_miniseq_results(df_res)
        if hla_lookup and all(k.isdigit() for k in hla_lookup.keys()):
            join_by = "sample_number"
    else:
        df_csv = pd.read_excel(filepath, sheet_name="complete csv data", header=None)
        hla_lookup = _parse_surfseq_results(df_csv)

    cases = []
    current_patient = None
    current_donors = []

    def _flush():
        nonlocal current_patient, current_donors
        if current_patient is None:
            return
        report_type = _detect_report_type(current_patient["_row"], current_donors)

        patient_dict = _build_person(current_patient["_row"], hla_lookup, join_by)

        donors = []
        for d_row in current_donors:
            donors.append(_build_person(d_row, hla_lookup, join_by))

        rpl_ref = {}
        if report_type == "rpl_couple" and donors:
            rpl_ref = compute_rpl_reference(patient_dict, donors[0])

        row0 = current_patient["_row"]
        methodology   = _clean_str(row0.get("methodology", ""))
        imgt_release  = _clean_str(row0.get("imgt/hla release", ""))
        coverage      = _clean_str(row0.get("coverage", ""))
        typing_status = _clean_str(row0.get("typing status complete/incomplete", ""))
        reviewer      = _clean_str(row0.get("this report has been reviewed and approved by", ""))

        cases.append({
            "report_type":    report_type,
            "nabl":           nabl,
            "with_logo":      True,
            "signature_stamp": False,
            "methodology":    methodology,
            "imgt_release":   imgt_release,
            "coverage":       coverage,
            "typing_status":  typing_status if typing_status else "Complete",
            "reviewer":       reviewer,
            "patient":        patient_dict,
            "donors":         donors,
            "rpl_reference":  rpl_ref,
        })

        current_patient = None
        current_donors = []

    for _, row in df_pd.iterrows():
        role = _clean_str(row.get("patient/donor", "")).lower()
        name = _clean_str(row.get("name", ""))
        if not name:
            continue

        if role.startswith("pati"):
            _flush()
            current_patient = {"_row": row}
        elif role == "donor" and current_patient is not None:
            current_donors.append(row)

    _flush()

    return cases


def get_case_summary(cases: list) -> list:
    summary = []
    for i, case in enumerate(cases):
        p = case["patient"]
        donor_names = [d["name"] for d in case["donors"]]
        summary.append({
            "index":       i,
            "patient":     p["name"],
            "donors":      ", ".join(donor_names) if donor_names else "—",
            "report_type": case["report_type"],
            "diagnosis":   p["diagnosis"],
            "report_date": p["report_date"],
            "nabl":        case["nabl"],
            "status":      case.get("typing_status", "Complete"),
        })
    return summary



if __name__ == "__main__":
    import json, sys

    files = [
        ("/data/Sethu/HLA-Typing-Report/TRANSPLANT MINISEQ SAMPLES DATA - SOFTWARE REPORT PREPARE.xlsx", True),
        ("/data/Sethu/HLA-Typing-Report/TRANSPLANT SURFSEQ SAMPLES DATA - SOFTWARE REPORT PREPARE.xlsx", False),
    ]

    for fpath, nabl in files:
        print(f"\n{'='*60}")
        print(f"Parsing: {fpath.split('/')[-1]}")
        cases = parse_excel(fpath, nabl=nabl)
        print(f"Found {len(cases)} cases:")
        for c in cases:
            p = c["patient"]
            donors = c["donors"]
            print(f"\n  Case: {p['name']} | type={c['report_type']} | nabl={c['nabl']}")
            print(f"    PIN={p['pin']}  SampleNo={p['sample_number']}")
            print(f"    Diagnosis: {p['diagnosis']}")
            print(f"    Report date: {p['report_date']}")
            for locus, alleles in p["hla"].items():
                a1, a2 = alleles
                print(f"    {locus:6s}: {a1 or '-':30s}  {a2 or '-'}")
            for d in donors:
                print(f"    DONOR: {d['name']} | rel={d['relationship']} | match={d['match']}")
                for locus, alleles in d["hla"].items():
                    a1, a2 = alleles
                    print(f"      {locus:6s}: {a1 or '-':30s}  {a2 or '-'}")
            if c["rpl_reference"]:
                print(f"    RPL ref: {c['rpl_reference']}")
