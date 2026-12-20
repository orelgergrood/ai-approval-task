"""Stage 3's rules: which document wins a field, which fields are compared across
documents (and how closely), and which fields a decision cannot do without.
Document numbers are the numeric prefixes of the packet's file names (01_ to 05_)."""

from __future__ import annotations

CLINICAL_NOTE = 2
LAB_REPORT = 4

# Height and weight are extracted as printed (value + unit); stage 3 converts them.
# (value field, unit field, derived field, factor to cm or kg, decimals kept)
BODY_MEASURES = [
    ('height_value', 'height_unit', 'height_cm', {'cm': 1, 'm': 100, 'in': 2.54, 'ft': 30.48}, 1),
    ('weight_value', 'weight_unit', 'weight_kg', {'kg': 1, 'g': 0.001, 'lb': 0.45359237}, 1),
]

# field -> documents in order of preference; the first one that states it wins.
SOURCE_PRIORITY = {
    'patient_name': [1, 2, 3, 4, 5],
    'date_of_birth': [1, 2, 3, 4, 5],
    'mrn': [2, 3, 4, 5],
    'sex': [1, 2, 3],
    'age_years': [1, 2, 3, 5],
    'height_cm': [2, 5],
    'weight_kg': [2, 5],
    'case_tracking_number': [1],
    'requesting_provider_name': [1, 2],
    'requesting_practice': [1],
    'procedure_name': [1, 2],
    'cpt_codes': [1],
    'diagnoses': [1],
    'requested_date_of_service': [1],
    'facility_name': [1],
    'facility_location': [1],
    'place_of_service': [1],
    'nodule_lobe': [3, 1, 2],
    'nodule_location_text': [3, 1, 2],
    'nodule_max_mm': [3, 1, 2],
    'nodule_dimensions_text': [3],
    'solid_component_mm': [3, 2],
    'ground_glass_mm': [3],
    'nodule_characteristics': [3, 1, 2],
    'lung_rads': [3, 1, 2],
    'pet_date': [2, 1],
    'pet_fdg_uptake': [2, 1],
    'pet_suv_max': [2, 1],
    'pet_suspicious_for_malignancy': [2, 1],
    'pet_no_nodal_uptake': [2],
    'pet_no_distant_mets': [2],
    'brock_risk_pct': [1, 2],
    'mayo_risk_pct': [1],
    'malignancy_impression': [3],
    'fev1_percent_predicted': [5, 2, 1],
    'dlco_percent_predicted': [5, 2],
    'dlco_measured': [5],
    'dlco_interpretation': [5],
    'wbc': [4],
    'hemoglobin': [4],
    'platelet_count': [4],
    'creatinine': [4],
    'egfr': [4],
    'bun': [4],
    'pt_seconds': [4],
    'inr': [4],
    'ptt_seconds': [4],
    'procedure_rationale': [1, 2],
}

# Coagulation status, in order of trust: the lab's own numbers against its reference
# ranges (abnormal wins), the lab's written statement, the same numbers when normal,
# then the clinical note's statement.
COAGULATION_LAB_FLAG = (LAB_REPORT, 'no_coagulopathy')
COAGULATION_NOTE_FLAG = (CLINICAL_NOTE, 'coagulation_normal')
# (value field, reference-range field) of the lab report.
COAGULATION_TESTS = [
    ('pt_seconds', 'pt_reference_range'),
    ('inr', 'inr_reference_range'),
    ('ptt_seconds', 'ptt_reference_range'),
    ('platelet_count', 'platelet_reference_range'),
]

# Every field that at least two documents state is compared, except these descriptive
# or free-text fields whose wording legitimately differs between documents.
NOT_COMPARED = {
    'procedure_name',
    'procedure_rationale',
    'alternatives_considered',
    'diagnoses',
    'diagnoses_text',
    'nodule_location_text',
    'nodule_characteristics',
    'pet_fdg_uptake',
    'labs_summary',
    'malignancy_impression',
    'dlco_interpretation',
    'tissue_sampling_evidence',
    'suitability_evidence',
}
# Numeric tolerance of a field that has none of its own (text is compared as written).
DEFAULT_TOLERANCE = 0

# field -> numeric tolerance (None: text compared ignoring case and punctuation).
# A contradiction in a CRITICAL field makes the request MANUAL_REVIEW.
CRITICAL_FIELDS = {
    'patient_name': None,
    'date_of_birth': None,
    'mrn': None,
    'sex': None,
    'nodule_lobe': None,
    'nodule_max_mm': 0.5,
    'lung_rads': None,
    'pet_suv_max': 0.05,
    'brock_risk_pct': 0.5,
    'fev1_percent_predicted': 0.5,
    'dlco_percent_predicted': 0.5,
}
# A difference in a MINOR field is reported and nothing more. Any other shared field
# is minor too, with DEFAULT_TOLERANCE.
MINOR_FIELDS = {
    'age_years': 0,
    'height_cm': 1.0,
    'weight_kg': 0.5,
    'pet_date': None,
    'solid_component_mm': 0.5,
}

# field -> how its values are put in one form before they are compared.
NORMALIZED_AS = {
    'lung_rads': 'lung_rads',
    'patient_name': 'person_name',
    'requesting_provider_name': 'person_name',
}

# Reports the packet may only summarise: when none of `documents` (the documents that
# are the report itself) states any of its `fields`, the output says so.
SUMMARIZED_REPORTS = [
    {
        'report': 'PET-CT',
        'fields': ['pet_suv_max', 'pet_fdg_uptake', 'pet_date', 'pet_suspicious_for_malignancy'],
        'documents': [],
    },
]

# Without these the information is insufficient: MANUAL_REVIEW.
REQUIRED_FIELDS = [
    'patient_name',
    'date_of_birth',
    'mrn',
    'procedure_name',
    'cpt_codes',
    'requested_date_of_service',
    'nodule_lobe',
    'nodule_max_mm',
    'lung_rads',
    'fev1_percent_predicted',
    'coagulation_status',
]
