"""The final output: the shape the task requires, plus the criteria, extra details
and data-quality notes."""

from __future__ import annotations

from pipeline.merge_check.limitations import derive_limitations
from pipeline.schemas.merge import MergeResult


def nodule_size(merge: MergeResult) -> str | None:
    """"18 x 15 mm" when a report gives both dimensions, else the largest one."""
    dimensions = merge.value('nodule_dimensions_text')
    largest = merge.value('nodule_max_mm')
    if dimensions:
        return dimensions
    size = f'{largest:g} mm' if largest else None
    return size


def build_final_output(
    merge: MergeResult,
    criteria: dict,
    finding: str,
    status: str,
    reason: str,
    contraindications: dict,
) -> dict:
    cpt_codes = [item['code'] for item in merge.value('cpt_codes', [])]
    diagnoses = [
        f'{item["icd10_code"]} {item["description"]}' for item in merge.value('diagnoses', [])
    ]
    final = {
        'case_id': merge.value('case_tracking_number'),
        'patient': {
            'name': merge.value('patient_name'),
            'date_of_birth': merge.value('date_of_birth'),
            'mrn': merge.value('mrn'),
        },
        'request': {
            'procedure': merge.value('procedure_name'),
            'cpt_codes': cpt_codes,
            'requested_date': merge.value('requested_date_of_service'),
        },
        'clinical_summary': {
            'finding': finding,
            'nodule_size': nodule_size(merge),
            'lung_rads': merge.value('lung_rads'),
            'suv_max': merge.value('pet_suv_max'),
            'fev1_percent': merge.value('fev1_percent_predicted'),
            'dlco_percent': merge.value('dlco_percent_predicted'),
            'coagulation_status': merge.value('coagulation_status'),
        },
        'recommendation': {'status': status, 'reason': reason},
        'criteria': criteria,
        'additional_details': {
            'requesting_provider': merge.value('requesting_provider_name'),
            'facility': {
                'name': merge.value('facility_name'),
                'location': merge.value('facility_location'),
                'place_of_service': merge.value('place_of_service'),
            },
            'diagnoses': diagnoses,
            'nodule_location': merge.value('nodule_location_text'),
            'nodule_characteristics': merge.value('nodule_characteristics'),
            'malignancy_risk': {
                'brock_pct': merge.value('brock_risk_pct'),
                'mayo_pct': merge.value('mayo_risk_pct'),
                'radiology_impression': merge.value('malignancy_impression'),
            },
            'procedure_rationale': merge.value('procedure_rationale'),
            'contraindications': contraindications,
        },
        'data_quality': {
            'critical_contradictions': [c.field for c in merge.critical_contradictions],
            'minor_contradictions': [
                {
                    'field': c.field,
                    'values_by_document': {str(doc): value for doc, value in c.values.items()},
                    'note': c.note,
                }
                for c in merge.minor_contradictions
            ],
            'missing_required': merge.missing_required,
            'limitations': derive_limitations(merge),
        },
    }
    return final
