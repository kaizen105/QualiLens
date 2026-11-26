from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class ComplaintCategory(str, Enum):
    CONTAMINATION_FOREIGN_MATTER = "CONTAMINATION_FOREIGN_MATTER"
    STERILITY_CONTAINER_CLOSURE = "STERILITY_CONTAINER_CLOSURE"
    PRODUCT_MIXUP_MISLABELING = "PRODUCT_MIXUP_MISLABELING"
    COUNTERFEIT_TAMPERING = "COUNTERFEIT_TAMPERING"
    ADVERSE_EVENT_SAFETY = "ADVERSE_EVENT_SAFETY"
    STABILITY_POTENCY_DEFECT = "STABILITY_POTENCY_DEFECT"
    PHYSICAL_DOSAGE_DEFECT = "PHYSICAL_DOSAGE_DEFECT"
    PACKAGING_LABEL_LEGIBILITY = "PACKAGING_LABEL_LEGIBILITY"
    LOGISTICS_TRANSIT_STORAGE = "LOGISTICS_TRANSIT_STORAGE"
    DOCUMENTATION_INQUIRY = "DOCUMENTATION_INQUIRY"
    UNCLASSIFIED_REVIEW_REQUIRED = "UNCLASSIFIED_REVIEW_REQUIRED"


@dataclass(frozen=True)
class CategoryMetadata:
    code: ComplaintCategory
    label: str
    base_tier: str  # "Critical" | "Major" | "Minor"


CATEGORY_REGISTRY: Dict[ComplaintCategory, CategoryMetadata] = {
    ComplaintCategory.CONTAMINATION_FOREIGN_MATTER: CategoryMetadata(
        code=ComplaintCategory.CONTAMINATION_FOREIGN_MATTER,
        label="Contamination / Foreign Matter / Microbial",
        base_tier="Critical",
    ),
    ComplaintCategory.STERILITY_CONTAINER_CLOSURE: CategoryMetadata(
        code=ComplaintCategory.STERILITY_CONTAINER_CLOSURE,
        label="Sterility / Container-Closure Integrity Breach",
        base_tier="Critical",
    ),
    ComplaintCategory.PRODUCT_MIXUP_MISLABELING: CategoryMetadata(
        code=ComplaintCategory.PRODUCT_MIXUP_MISLABELING,
        label="Product Mix-Up / Mislabeling / Packaging Error",
        base_tier="Critical",
    ),
    ComplaintCategory.COUNTERFEIT_TAMPERING: CategoryMetadata(
        code=ComplaintCategory.COUNTERFEIT_TAMPERING,
        label="Suspected Counterfeit / Tampering",
        base_tier="Critical",
    ),
    ComplaintCategory.ADVERSE_EVENT_SAFETY: CategoryMetadata(
        code=ComplaintCategory.ADVERSE_EVENT_SAFETY,
        label="Adverse Event / Safety Overlap",
        base_tier="Critical",
    ),
    ComplaintCategory.STABILITY_POTENCY_DEFECT: CategoryMetadata(
        code=ComplaintCategory.STABILITY_POTENCY_DEFECT,
        label="Chemical / Physical Stability or Potency Defect",
        base_tier="Major",
    ),
    ComplaintCategory.PHYSICAL_DOSAGE_DEFECT: CategoryMetadata(
        code=ComplaintCategory.PHYSICAL_DOSAGE_DEFECT,
        label="Physical / Dosage-Form Defect",
        base_tier="Major",
    ),
    ComplaintCategory.PACKAGING_LABEL_LEGIBILITY: CategoryMetadata(
        code=ComplaintCategory.PACKAGING_LABEL_LEGIBILITY,
        label="Primary Packaging / Labeling Legibility Defect",
        base_tier="Major",
    ),
    ComplaintCategory.LOGISTICS_TRANSIT_STORAGE: CategoryMetadata(
        code=ComplaintCategory.LOGISTICS_TRANSIT_STORAGE,
        label="Secondary Packaging / Transit / Cold-Chain Excursion",
        base_tier="Minor",
    ),
    ComplaintCategory.DOCUMENTATION_INQUIRY: CategoryMetadata(
        code=ComplaintCategory.DOCUMENTATION_INQUIRY,
        label="Documentation / Supply / Quality Inquiry",
        base_tier="Minor",
    ),
    ComplaintCategory.UNCLASSIFIED_REVIEW_REQUIRED: CategoryMetadata(
        code=ComplaintCategory.UNCLASSIFIED_REVIEW_REQUIRED,
        label="Unclassified / Requires Manual QA Classification",
        base_tier="Major",
    ),
}

# Deterministic keyword rules evaluated strictly against verified complaint text
_SIGNAL_KEYWORDS: Dict[str, tuple[str, ...]] = {
    "contamination_or_foreign_matter": (
        "contaminat", "foreign matter", "foreign object", "foreign particle",
        "particulate", "mold", "mould", "microbial", "bacteria", "fungus", "hair", "glass shard", "insect",
    ),
    "sterility_or_closure_compromised": (
        "steril", "compromises the sterility", "blister pack", "blister seal",
        "broken seal", "container closure", "container-closure", "cracked vial", "unsealed vial",
    ),
    "mixup_or_mislabeling": (
        "mix-up", "mix up", "mixup", "mislabel", "wrong tablet", "wrong capsule",
        "wrong product", "wrong strength", "wrong label", "mismatched lot", "mismatched label", "wrong leaflet",
    ),
    "tampering_or_counterfeit": (
        "counterfeit", "tamper", "tampered", "tamper-evident", "fake packaging", "suspicious seal",
    ),
    "adverse_event_or_patient_harm": (
        "adverse event", "adverse reaction", "side effect", "allergic", "anaphylaxis",
        "hospitaliz", "patient harm", "injured", "rash", "vomiting", "lack of effect", "therapeutic failure",
    ),
    "stability_or_physical_change": (
        "discolour", "discolor", "faded", "unusual odor", "foul smell", "melted",
        "clump", "precipitat", "turbid", "assay", "potency", "dissolution", "degrad",
    ),
    "physical_dosage_defect": (
        "broken tablet", "chipped tablet", "cracked tablet", "crushed tablet",
        "empty capsule", "missing tablet", "leaking bottle", "leaked during", "leaking syringe",
    ),
    "packaging_label_legibility": (
        "torn label", "smudged", "illegible", "missing expiry", "faded print", "damaged blister",
    ),
    "cold_chain_or_storage_excursion": (
        "cold chain", "cold-chain", "temperature excursion", "frozen", "overheated", "storage temp",
    ),
    "logistics_transit_damage": (
        "transit", "shipping", "crushed box", "crushed carton", "outer carton", "outer box", "wet box",
    ),
    "documentation_inquiry": (
        "certificate of analysis", "coa", "documentation inquiry", "general inquiry", "information request",
    ),
    "multi_unit_or_systemic_scope": (
        "multiple batches", "entire batch", "entire lot", "hospital", "distributor", "warehouse",
    ),
}


@dataclass
class ClassificationResult:
    category: ComplaintCategory
    metadata: CategoryMetadata
    verified_signals: Dict[str, bool]
    matched_evidence: List[str] = field(default_factory=list)
    pv_safety_review_needed: bool = False
    meddra_coding_note: Optional[str] = None


def extract_deterministic_signals(
    verified_text: str,
    llm_signals: Optional[Dict[str, bool]] = None,
) -> tuple[Dict[str, bool], List[str]]:
    """
    Combines deterministic keyword matching on verified source text with validated
    LLM boolean signal proposals.
    """
    norm_text = " ".join((verified_text or "").lower().split())
    signals: Dict[str, bool] = {key: False for key in _SIGNAL_KEYWORDS}
    matched_evidence: List[str] = []

    for signal_name, keywords in _SIGNAL_KEYWORDS.items():
        for kw in keywords:
            if kw in norm_text:
                signals[signal_name] = True
                matched_evidence.append(f"keyword '{kw}' -> {signal_name}")
                break

    if llm_signals:
        for signal_name, val in llm_signals.items():
            if signal_name in signals and bool(val) and not signals[signal_name]:
                signals[signal_name] = True
                matched_evidence.append(f"llm_signal -> {signal_name}")

    return signals, matched_evidence


def classify_complaint(
    verified_text: str,
    llm_signals: Optional[Dict[str, bool]] = None,
    proposed_category: Optional[str] = None,
) -> ClassificationResult:
    """
    Deterministically assigns the highest-priority applicable ComplaintCategory.
    An LLM category proposal cannot downgrade critical quality or safety signals present in verified text.
    """
    signals, matched_evidence = extract_deterministic_signals(verified_text, llm_signals)

    # Strict precedence: Critical categories first, then Major, then Minor
    if signals["contamination_or_foreign_matter"]:
        cat = ComplaintCategory.CONTAMINATION_FOREIGN_MATTER
    elif signals["sterility_or_closure_compromised"]:
        cat = ComplaintCategory.STERILITY_CONTAINER_CLOSURE
    elif signals["mixup_or_mislabeling"]:
        cat = ComplaintCategory.PRODUCT_MIXUP_MISLABELING
    elif signals["tampering_or_counterfeit"]:
        cat = ComplaintCategory.COUNTERFEIT_TAMPERING
    elif signals["adverse_event_or_patient_harm"]:
        cat = ComplaintCategory.ADVERSE_EVENT_SAFETY
    elif signals["stability_or_physical_change"]:
        cat = ComplaintCategory.STABILITY_POTENCY_DEFECT
    elif signals["physical_dosage_defect"]:
        cat = ComplaintCategory.PHYSICAL_DOSAGE_DEFECT
    elif signals["packaging_label_legibility"]:
        cat = ComplaintCategory.PACKAGING_LABEL_LEGIBILITY
    elif signals["cold_chain_or_storage_excursion"] or signals["logistics_transit_damage"]:
        cat = ComplaintCategory.LOGISTICS_TRANSIT_STORAGE
    elif signals["documentation_inquiry"]:
        cat = ComplaintCategory.DOCUMENTATION_INQUIRY
    elif proposed_category:
        # Use valid LLM-proposed canonical category only when deterministic rules found no stronger match
        normalized_prop = proposed_category.strip().upper()
        try:
            cat = ComplaintCategory(normalized_prop)
            matched_evidence.append(f"llm_proposed_category -> {cat.value}")
        except ValueError:
            cat = ComplaintCategory.UNCLASSIFIED_REVIEW_REQUIRED
    else:
        cat = ComplaintCategory.UNCLASSIFIED_REVIEW_REQUIRED

    pv_needed = signals["adverse_event_or_patient_harm"] or cat == ComplaintCategory.ADVERSE_EVENT_SAFETY
    meddra_note = None
    if pv_needed:
        meddra_note = (
            "Potential adverse drug experience / clinical safety overlap detected. "
            "MedDRA coding (licensed MSSO terminology; not bundled in QualiLens) and "
            "Pharmacovigilance evaluation under applicable safety reporting procedures "
            "(e.g., 21 CFR 310.305 / 514.80) should be performed by qualified personnel."
        )

    return ClassificationResult(
        category=cat,
        metadata=CATEGORY_REGISTRY[cat],
        verified_signals=signals,
        matched_evidence=matched_evidence,
        pv_safety_review_needed=pv_needed,
        meddra_coding_note=meddra_note,
    )
