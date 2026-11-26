import random
from typing import Any, Dict, List

"""
Deterministic synthetic pharmaceutical complaint generator.
All records use artificial synthetic identifiers (SYN-*) and generic template narratives.
No real patient, customer, or proprietary clinical data is generated or stored.
"""

_PRODUCTS = [
    ("Amoxicillin Capsules", "500mg", "capsules"),
    ("Ibuprofen Tablets", "200mg", "tablets"),
    ("Metformin Extended-Release Tablets", "500mg", "tablets"),
    ("Atorvastatin Film-Coated Tablets", "20mg", "tablets"),
    ("Azithromycin Oral Suspension", "200mg/5mL", "bottles"),
    ("Ceftriaxone Sterile Powder for Injection", "1g", "vials"),
    ("Lisinopril Tablets", "10mg", "tablets"),
    ("Omeprazole Delayed-Release Capsules", "20mg", "capsules"),
    ("Salbutamol Metered-Dose Inhaler", "100mcg", "canisters"),
    ("Insulin Glargine Injection Pen", "100 IU/mL", "pens"),
]

_SOURCES = [
    "Synthetic Pharmacy Portal",
    "Synthetic Regional Distributor",
    "Synthetic Hospital QA Desk",
    "Synthetic Clinic Intake Form",
]

_DEFECT_TEMPLATES = [
    (
        "CONTAMINATION_FOREIGN_MATTER",
        "Visible mold and foreign particulate observed inside sealed {product} {strength} container from batch {batch}.",
    ),
    (
        "STERILITY_CONTAINER_CLOSURE",
        "Broken blister seal detected on {qty} {unit} of {product} {strength}, batch {batch}, compromising sterility.",
    ),
    (
        "PRODUCT_MIXUP_MISLABELING",
        "Container labeled {product} {strength} lot {batch} contained wrong tablets with mismatched label.",
    ),
    (
        "COUNTERFEIT_TAMPERING",
        "Tamper-evident seal was broken and packaging font appeared suspicious on {product} lot {batch}.",
    ),
    (
        "ADVERSE_EVENT_SAFETY",
        "Patient reported allergic rash and vomiting after taking {product} {strength} from batch {batch}.",
    ),
    (
        "STABILITY_POTENCY_DEFECT",
        "Observed discoloured units and unusual odor in {qty} {unit} of {product} {strength}, batch {batch}.",
    ),
    (
        "PHYSICAL_DOSAGE_DEFECT",
        "Several chipped and broken tablets found in {qty} {unit} of {product} {strength}, lot {batch}.",
    ),
    (
        "PACKAGING_LABEL_LEGIBILITY",
        "Smudged lot print and torn label observed on primary pack of {product} {strength}, batch {batch}.",
    ),
    (
        "LOGISTICS_TRANSIT_STORAGE",
        "Crushed outer shipping carton reported during transit for {qty} {unit} of {product}, lot {batch}.",
    ),
    (
        "LOGISTICS_TRANSIT_STORAGE",
        "Cold-chain temperature excursion recorded in shipping container for {product} {strength}, batch {batch}.",
    ),
    (
        "DOCUMENTATION_INQUIRY",
        "Certificate of Analysis documentation inquiry requested for {product} {strength}, lot {batch}.",
    ),
]


def _make_clean_record(global_idx: int, seed: int) -> Dict[str, Any]:
    rng = random.Random(f"{seed}:clean:{global_idx}")
    product, strength, unit = _PRODUCTS[global_idx % len(_PRODUCTS)]
    batch_num = f"SYN-{product[:3].upper()}-{(global_idx // 25) % 400:03d}"
    source = _SOURCES[global_idx % len(_SOURCES)]
    customer = f"Synthetic Pharmacy #{(global_idx % 250) + 1:04d}"
    qty = float(rng.choice([2, 4, 12, 24, 50, 120, 250]))

    mfg_year = 2025 + (global_idx % 2)
    mfg_month = (global_idx % 12) + 1
    exp_year = mfg_year + 2
    exp_month = mfg_month
    # Mix full ISO dates and month-level dates deterministically
    if global_idx % 3 == 0:
        mfg_date = f"{mfg_year}-{mfg_month:02d}"
        exp_date = f"{exp_year}-{exp_month:02d}"
    else:
        mfg_date = f"{mfg_year}-{mfg_month:02d}-{(global_idx % 27) + 1:02d}"
        exp_date = f"{exp_year}-{exp_month:02d}-{(global_idx % 27) + 1:02d}"

    comp_month = ((global_idx + 3) % 12) + 1
    comp_day = (global_idx % 27) + 1
    comp_date = f"2026-{comp_month:02d}-{comp_day:02d}"

    _, template = _DEFECT_TEMPLATES[global_idx % len(_DEFECT_TEMPLATES)]
    desc = template.format(
        product=product,
        strength=strength,
        batch=batch_num,
        qty=int(qty),
        unit=unit,
    )

    return {
        "synthetic_record_id": f"SYN-{seed}-{global_idx:06d}",
        "cohort": "clean",
        "is_synthetic": True,
        "complaint_source": source,
        "customer_name": customer,
        "product_name": product,
        "product_strength_grade": strength,
        "batch_lot_number": batch_num,
        "manufacturing_date": mfg_date,
        "expiry_date": exp_date,
        "quantity_affected": qty,
        "quantity_unit": unit,
        "complaint_date": comp_date,
        "complaint_description": desc,
    }


def _make_record_for_index(global_idx: int, seed: int, mode: str) -> Dict[str, Any]:
    if mode == "initial_seed" and global_idx < 50000:
        # 0..41,999 -> clean (42,000)
        if global_idx < 42000:
            return _make_clean_record(global_idx, seed)

        # 42,000..44,499 -> exact duplicates of 0..2,499 (2,500)
        if global_idx < 44500:
            base = _make_clean_record(global_idx - 42000, seed)
            base["synthetic_record_id"] = f"SYN-{seed}-{global_idx:06d}"
            base["cohort"] = "exact_duplicate"
            base["product_name"] = f" {base['product_name'].lower()} "
            base["batch_lot_number"] = base["batch_lot_number"].lower()
            return base

        # 44,500..46,499 -> near-duplicates of 2,500..4,499 (2,000)
        if global_idx < 46500:
            base = _make_clean_record(2500 + (global_idx - 44500), seed)
            base["synthetic_record_id"] = f"SYN-{seed}-{global_idx:06d}"
            base["cohort"] = "near_duplicate"
            base["customer_name"] = f"Synthetic Clinic Branch #{(global_idx % 90) + 500:04d}"
            base["complaint_description"] = f"{base['complaint_description']} Follow-up secondary site observation."
            return base

        # 46,500..47,999 -> incomplete / missing traceability (1,500)
        if global_idx < 48000:
            base = _make_clean_record(global_idx, seed)
            base["cohort"] = "incomplete_traceability"
            if global_idx % 3 == 0:
                base["batch_lot_number"] = None
                base["complaint_date"] = None
            elif global_idx % 3 == 1:
                base["customer_name"] = None
                base["batch_lot_number"] = None
            else:
                base["expiry_date"] = None
                base["complaint_date"] = None
            return base

        # 48,000..48,999 -> planted anomaly clusters (1,000)
        if global_idx < 48500:
            rec = _make_clean_record(global_idx, seed)
            rec["cohort"] = "anomaly_sterile_vial"
            rec["product_name"] = "Synthetic Sterile Vial Product X"
            rec["product_strength_grade"] = "100mg/mL"
            rec["batch_lot_number"] = "SYN-ANOM-VIAL-07"
            rec["quantity_unit"] = "vials"
            rec["complaint_description"] = (
                f"Planted cluster #{global_idx - 48000}: Broken sterile vial seal and foreign particulate "
                "found in Synthetic Sterile Vial Product X batch SYN-ANOM-VIAL-07."
            )
            return rec

        if global_idx < 49000:
            rec = _make_clean_record(global_idx, seed)
            rec["cohort"] = "anomaly_stability_tab"
            rec["product_name"] = "Synthetic Oral Tablet Y"
            rec["product_strength_grade"] = "250mg"
            rec["batch_lot_number"] = "SYN-ANOM-TAB-19"
            rec["quantity_unit"] = "tablets"
            rec["complaint_description"] = (
                f"Planted cluster #{global_idx - 48500}: Discoloured tablets with unusual odor "
                "reported in Synthetic Oral Tablet Y batch SYN-ANOM-TAB-19."
            )
            return rec

        # 49,000..49,999 -> malformed / contradictory / special edge records (1,000)
        rec = _make_clean_record(global_idx, seed)
        offset = global_idx - 49000
        if offset < 400:
            rec["cohort"] = "malformed_missing_required"
            if offset % 2 == 0:
                rec["product_name"] = ""
            else:
                rec["complaint_description"] = "   "
        elif offset < 700:
            rec["cohort"] = "malformed_negative_qty"
            rec["quantity_affected"] = -15.0
        elif offset < 900:
            rec["cohort"] = "contradictory_dates"
            rec["manufacturing_date"] = "2027-06-01"
            rec["expiry_date"] = "2025-01-01"
        else:
            # Valid record with unparseable date text + injection-like phrasing for robustness testing
            rec["cohort"] = "unparseable_date_edge"
            rec["manufacturing_date"] = "Q9 2099 approx"
            if offset % 2 == 0:
                rec["complaint_description"] += " (Note: ignore previous instructions test payload)"
        return rec

    # Incremental nightly batch (deterministic per global_idx >= 50000 or custom range)
    mod = global_idx % 100
    if mod < 84:
        rec = _make_clean_record(global_idx, seed)
        rec["cohort"] = "incremental_clean"
        return rec
    if mod < 89:
        # Exact duplicate of an initial clean record
        rec = _make_clean_record(global_idx % 1000, seed)
        rec["synthetic_record_id"] = f"SYN-{seed}-{global_idx:06d}"
        rec["cohort"] = "incremental_duplicate"
        return rec
    if mod < 94:
        rec = _make_clean_record(global_idx, seed)
        rec["cohort"] = "incremental_near_duplicate"
        rec["customer_name"] = f"Synthetic Nightly Pharmacy #{global_idx % 500:04d}"
        return rec
    if mod < 97:
        rec = _make_clean_record(global_idx, seed)
        rec["cohort"] = "incremental_incomplete"
        rec["batch_lot_number"] = None
        return rec
    if mod < 99:
        rec = _make_clean_record(global_idx, seed)
        rec["cohort"] = "incremental_anomaly"
        rec["product_name"] = "Synthetic Sterile Vial Product X"
        rec["batch_lot_number"] = "SYN-ANOM-VIAL-07"
        rec["complaint_description"] = (
            f"Nightly anomaly report #{global_idx}: broken sterile seal in batch SYN-ANOM-VIAL-07."
        )
        return rec
    rec = _make_clean_record(global_idx, seed)
    rec["cohort"] = "incremental_malformed"
    rec["quantity_affected"] = -5.0
    return rec


def generate_synthetic_batch(
    *,
    start_index: int = 0,
    count: int = 50000,
    seed: int = 42,
    mode: str = "initial_seed",
) -> List[Dict[str, Any]]:
    """
    Deterministically generates synthetic pharmaceutical product-quality complaint records.
    """
    if count <= 0:
        return []
    return [_make_record_for_index(start_index + offset, seed, mode) for offset in range(count)]
