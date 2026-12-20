"""Stage 2's results for the supplied case, written out by hand from the five
PDFs: what a correct extraction returns. Stage 3 and 4 tests start from them."""

from __future__ import annotations

from pipeline.fact_extraction.prompts.fields import FIELDS, TITLES
from pipeline.schemas.documents import Document, ExtractedText, Page
from pipeline.schemas.facts import DocumentFacts

NAME = 'Margaret A. Johnson'
DOB = '1952-03-15'

STATED = {
    1: {
        'case_tracking_number': 'PA-2025-847291',
        'patient_name': NAME,
        'date_of_birth': DOB,
        'age_years': 72,
        'sex': 'female',
        'requesting_provider_name': 'David Chen, MD',
        'requesting_provider_specialty': 'Pulmonology',
        'procedure_name': 'Robotic-Assisted Transbronchial Lung Biopsy',
        'cpt_codes': [
            {'code': '31629', 'description': 'Bronchoscopy with transbronchial lung biopsy'},
            {'code': '31632', 'description': 'each additional lobe'},
            {'code': '77012', 'description': 'CT guidance for needle placement'},
        ],
        'diagnoses': [{'icd10_code': 'R91.1', 'description': 'Solitary pulmonary nodule'}],
        'requested_date_of_service': '2025-12-10',
        'facility_name': 'UC Davis Medical Center',
        'facility_location': 'Sacramento, CA',
        'place_of_service': 'Hospital Outpatient (22)',
        'nodule_lobe': 'RUL',
        'nodule_max_mm': 18,
        'lung_rads': '4B',
        'pet_suv_max': 4.2,
        'brock_risk_pct': 68,
        'mayo_risk_pct': 71,
        'fev1_percent_predicted': 62,
        'procedure_rationale': ['peripheral lesion not reachable by conventional bronchoscopy'],
    },
    2: {
        'patient_name': NAME,
        'date_of_birth': DOB,
        'age_years': 72,
        'mrn': '847291',
        'height_value': 162.6,
        'height_unit': 'cm',
        'weight_value': 70.8,
        'weight_unit': 'kg',
        'nodule_lobe': 'RUL',
        'nodule_max_mm': 18,
        'lung_rads': '4B',
        'pet_suv_max': 4.2,
        'brock_risk_pct': 68,
        'tissue_sampling_recommended': True,
        'tissue_sampling_evidence': 'Recommend robotic-assisted transbronchial biopsy',
        'fev1_percent_predicted': 62,
        'dlco_percent_predicted': 58,
        'coagulation_normal': True,
    },
    3: {
        'patient_name': NAME,
        'date_of_birth': DOB,
        'age_years': 72,
        'sex': 'female',
        'mrn': '847291',
        'nodule_lobe': 'RUL',
        'nodule_location_text': 'Right upper lobe, posterior segment',
        'nodule_max_mm': 18,
        'nodule_dimensions_text': '18 x 15 mm',
        'lung_rads': '4B',
        'tissue_sampling_recommended': True,
        'tissue_sampling_evidence': 'PET-CT and tissue sampling recommended',
    },
    4: {
        'patient_name': NAME,
        'date_of_birth': DOB,
        'mrn': '847291',
        'platelet_count': 245,
        'platelet_reference_range': '150-400',
        'pt_seconds': 12.1,
        'pt_reference_range': '11.0-13.5',
        'inr': 1.0,
        'inr_reference_range': '0.9-1.1',
        'ptt_seconds': 28.4,
        'ptt_reference_range': '25.0-35.0',
        'abnormal_results': [],
        'no_coagulopathy': True,
        'suitable_for_invasive_procedures': True,
        'suitability_evidence': 'Patient is suitable for invasive procedures',
    },
    5: {
        'patient_name': NAME,
        'date_of_birth': DOB,
        'age_years': 73,
        'mrn': '847291',
        'height_value': 163,
        'height_unit': 'cm',
        'weight_value': 70.8,
        'weight_unit': 'kg',
        'fev1_percent_predicted': 62,
        'dlco_percent_predicted': 58,
        'suitable_for_bronchoscopy': True,
        'suitability_evidence': 'patient would tolerate bronchoscopic procedures',
    },
}


def facts_of(doc_id: int, **changes) -> dict:
    """All fields of the document's schema: the stated ones, the rest null."""
    stated = {**STATED[doc_id], **changes}
    unknown = set(stated) - set(FIELDS[doc_id])
    if unknown:
        raise KeyError(f'not fields of document {doc_id}: {sorted(unknown)}')
    facts = {field: stated.get(field) for field in FIELDS[doc_id]}
    return facts


def document_facts(changes: dict[int, dict] | None = None) -> list[DocumentFacts]:
    """The five documents' facts; `changes` overrides fields of a document."""
    changes = changes or {}
    results = [
        DocumentFacts(doc_id, TITLES[doc_id], facts_of(doc_id, **changes.get(doc_id, {})), 100, 50, 1.0)
        for doc_id in sorted(STATED)
    ]
    return results


def small_text() -> ExtractedText:
    """Two short documents for the view tests."""
    documents = [Document(2, '02_note.pdf', 1), Document(4, '04_lab.pdf', 1)]
    pages = [
        Page(2, '02_note.pdf', 1, 'FEV1 62% predicted. Recommend robotic-assisted transbronchial biopsy.'),
        Page(4, '04_lab.pdf', 1, 'INR 1.0   Platelet Count 245'),
    ]
    text = ExtractedText(documents, pages)
    return text
