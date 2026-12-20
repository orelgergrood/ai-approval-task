"""The facts to read from each document: field name -> JSON-schema property.

Every property is a plain type: no null, no union. A fact the document does not state
is left out of the tool call (stage 2 fills it back in as None). This keeps each
document's schema simple and inside the Anthropic limits on union-typed and optional
parameters. Identifiers the decision does not need (MBI, address, phones, NPI, Tax ID,
race) are in no list. Every document also lists its documented contraindications and its
explicit "no contraindication" statements (quote, procedure, condition)."""

from __future__ import annotations

TITLES = {
    1: 'Prior Authorization Request Form',
    2: 'Clinical Notes (H&P)',
    3: 'CT Chest Report',
    4: 'Laboratory Results',
    5: 'Pulmonary Function Tests',
}


def text(description: str) -> dict:
    field = {'type': 'string', 'description': description}
    return field


def number(description: str) -> dict:
    field = {'type': 'number', 'description': description}
    return field


def integer(description: str) -> dict:
    field = {'type': 'integer', 'description': description}
    return field


def flag(description: str) -> dict:
    field = {'type': 'boolean', 'description': description}
    return field


def choice(description: str, values: list[str]) -> dict:
    field = {'type': 'string', 'enum': values, 'description': description}
    return field


def texts(description: str) -> dict:
    field = {'type': 'array', 'items': {'type': 'string'}, 'description': description}
    return field


def records(description: str, first: str, second: str) -> dict:
    item = {
        'type': 'object',
        'additionalProperties': False,
        'required': [first, second],
        'properties': {first: {'type': 'string'}, second: {'type': 'string'}},
    }
    field = {'type': 'array', 'items': item, 'description': description}
    return field


def statements(description: str) -> dict:
    """A list of quoted statements: the quote is required, the procedure it is about and
    its condition are left out when the document gives none."""
    item = {
        'type': 'object',
        'additionalProperties': False,
        'required': ['quote'],
        'properties': {
            'quote': {'type': 'string', 'description': 'Verbatim quote from the document'},
            'procedure': {
                'type': 'string',
                'description': (
                    'The procedure, procedure component or approach the statement is about, '
                    'as the document words it (for example bronchoscopy, general anesthesia, '
                    'a biopsy route); leave out only when the statement names none'
                ),
            },
            'condition': {
                'type': 'string',
                'description': (
                    'A condition or reservation attached to the statement, for example '
                    '"until the medication is stopped"; leave out when there is none'
                ),
            },
        },
    }
    field = {'type': 'array', 'items': item, 'description': description}
    return field


LOBE = choice('Lobe of the main nodule: RUL, RML, RLL, LUL or LLL', ['RUL', 'RML', 'RLL', 'LUL', 'LLL'])
SEX = choice('female or male', ['female', 'male'])
HEIGHT_UNIT = choice('Unit printed next to the height: cm, m, in or ft', ['cm', 'm', 'in', 'ft'])
WEIGHT_UNIT = choice('Unit printed next to the weight: kg, g or lb', ['kg', 'g', 'lb'])
BODY = {
    'height_text': text(
        'The height exactly as printed, character for character (for example 5\'4" or 163 cm)'
    ),
    'height_value': number(
        'Height number exactly as printed, not converted. Only for a height printed in a single '
        'unit; leave out for combined feet-and-inches notation (never 5.4 for 5\'4")'
    ),
    'height_unit': HEIGHT_UNIT,
    'weight_value': number('Weight number exactly as printed, not converted'),
    'weight_unit': WEIGHT_UNIT,
}

PATIENT = {
    'patient_name': text('Full name as "First M. Last"'),
    'date_of_birth': text('YYYY-MM-DD'),
    'age_years': integer('Age as printed in this document'),
    'sex': SEX,
    'mrn': text('Medical record number'),
}
NODULE = {
    'nodule_lobe': LOBE,
    'nodule_location_text': text(
        'Location as written (lobe, segment, peripheral or central)'
    ),
    'nodule_max_mm': number('Largest nodule dimension in mm'),
    'nodule_characteristics': texts('Short descriptors, e.g. part-solid, spiculated'),
    'lung_rads': text('Lung-RADS category, e.g. 4B'),
}
PET = {
    'pet_date': text('PET-CT date'),
    'pet_fdg_uptake': text('FDG uptake as written, e.g. moderate or FDG-avid'),
    'pet_suv_max': number('SUVmax'),
    'pet_suspicious_for_malignancy': flag('PET described as concerning for malignancy'),
}
BROCK = {'brock_risk_pct': number('Brock model malignancy probability, %')}
# In every document. Left out = the document does not address contraindications;
# `no_contraindication_statements` = it says there is none; `contraindications` = it
# documents one. Stage 4 tells the three states apart.
CONTRAINDICATIONS = {
    'contraindications': statements(
        'Every explicit statement that the patient has a contraindication to, is unsuitable '
        'for, is not a candidate for, should avoid, or must postpone a procedure, a procedure '
        'component, anesthesia or an approach (including an alternative the document rejects '
        'for this reason). A risk factor, a comparison of the risks of two procedures or a '
        'preference for one procedure over another is not a contraindication by itself: it '
        'belongs here only when the document also states unsuitability, avoidance or '
        'postponement. Put such a rationale in procedure_rationale or alternatives_considered '
        'when this document has those fields. A statement that a lesion cannot be reached '
        'through a particular approach is unsuitability for that approach: name that approach '
        'in the procedure.'
    ),
    'no_contraindication_statements': statements(
        'Every explicit statement that there is no contraindication to, or that the patient is '
        'suitable for or would tolerate, a procedure, a procedure component, anesthesia or an '
        'approach.'
    ),
}

FIELDS = {
    1: {
        'case_tracking_number': text('Tracking # of the request'),
        'patient_name': PATIENT['patient_name'],
        'date_of_birth': PATIENT['date_of_birth'],
        'age_years': PATIENT['age_years'],
        'sex': PATIENT['sex'],
        'requesting_provider_name': text('Requesting provider name'),
        'requesting_provider_specialty': text('Specialty'),
        'requesting_practice': text('Practice name'),
        'procedure_name': text('Procedure or service requested'),
        'cpt_codes': records('Every CPT code listed', 'code', 'description'),
        'diagnoses': records('Every ICD-10 diagnosis listed', 'icd10_code', 'description'),
        'requested_date_of_service': text('Requested date of service of the procedure'),
        'facility_name': text('Facility where the procedure will be performed'),
        'facility_location': text('City and state of the facility'),
        'place_of_service': text('Place of service'),
        **NODULE,
        **PET,
        **BROCK,
        'mayo_risk_pct': number('Mayo Clinic model malignancy probability, %'),
        'procedure_rationale': texts(
            'Each reason given for choosing this procedure, including a preference based on '
            'lower risk'
        ),
        'alternatives_considered': texts(
            'Each alternative considered, with why it was not chosen, including a comparison '
            'of risks that favors the chosen procedure'
        ),
        'fev1_percent_predicted': number('FEV1 % predicted, if mentioned'),
        **CONTRAINDICATIONS,
    },
    2: {
        **PATIENT,
        **BODY,
        'requesting_provider_name': text('Author and treating physician'),
        **NODULE,
        **PET,
        **BROCK,
        'pet_no_nodal_uptake': flag('PET: no mediastinal or hilar nodal uptake'),
        'pet_no_distant_mets': flag('PET: no distant metastases'),
        'solid_component_mm': number('Solid component size in mm'),
        'diagnoses_text': texts('Assessment diagnoses as written'),
        'procedure_name': text('Procedure the physician recommends'),
        'procedure_rationale': texts('Each reason given for choosing this procedure'),
        'tissue_sampling_recommended': flag('Does the note recommend tissue sampling?'),
        'tissue_sampling_evidence': text('Verbatim quote supporting it'),
        'fev1_percent_predicted': number('FEV1 % predicted'),
        'dlco_percent_predicted': number('DLCO % predicted'),
        'labs_summary': text('What the note says about the labs (CBC, BMP, PT/INR)'),
        'coagulation_normal': flag('PT/INR stated normal'),
        **CONTRAINDICATIONS,
    },
    3: {
        **PATIENT,
        'exam_date': text('CT exam date'),
        **NODULE,
        'nodule_dimensions_text': text('Full dimensions as written, e.g. "18 x 15 mm"'),
        'solid_component_mm': number('Solid component in mm'),
        'ground_glass_mm': number('Ground-glass component in mm'),
        'malignancy_impression': text("Radiologist's qualitative malignancy impression"),
        'tissue_sampling_recommended': flag('Does the impression recommend tissue sampling?'),
        'tissue_sampling_evidence': text('Verbatim quote supporting it'),
        **CONTRAINDICATIONS,
    },
    4: {
        'patient_name': PATIENT['patient_name'],
        'date_of_birth': PATIENT['date_of_birth'],
        'mrn': PATIENT['mrn'],
        'collection_date': text('Collection date'),
        'wbc': number('WBC x10^3/uL'),
        'hemoglobin': number('Hemoglobin g/dL'),
        'platelet_count': number('Platelets x10^3/uL'),
        'creatinine': number('Creatinine mg/dL'),
        'egfr': number('eGFR'),
        'bun': number('BUN mg/dL'),
        'pt_seconds': number('PT in seconds'),
        'pt_reference_range': text('PT reference range exactly as printed, e.g. "11.0-13.5"'),
        'inr': number('INR'),
        'inr_reference_range': text('INR reference range exactly as printed'),
        'ptt_seconds': number('PTT in seconds'),
        'ptt_reference_range': text('PTT reference range exactly as printed'),
        'platelet_reference_range': text('Platelet count reference range exactly as printed'),
        'abnormal_results': texts(
            'Every result the report flags as abnormal or prints outside its reference '
            'range, as written; an empty list when the report flags none'
        ),
        'no_coagulopathy': flag('The report states no evidence of coagulopathy'),
        'suitable_for_invasive_procedures': flag(
            'The report states the patient is suitable for invasive procedures'
        ),
        'suitability_evidence': text('Verbatim quote supporting it'),
        **CONTRAINDICATIONS,
    },
    5: {
        'patient_name': PATIENT['patient_name'],
        'date_of_birth': PATIENT['date_of_birth'],
        'age_years': PATIENT['age_years'],
        'mrn': PATIENT['mrn'],
        **BODY,
        'test_date': text('PFT date'),
        'fev1_pre_bd_l': number('FEV1 pre-bronchodilator, L'),
        'fev1_percent_predicted': number('FEV1 pre-bronchodilator % predicted'),
        'fev1_predicted_l': number('FEV1 predicted, L'),
        'fev1_post_bd_l': number('FEV1 post-bronchodilator, L'),
        'fev1_post_bd_percent_predicted': number('FEV1 post-bronchodilator % predicted'),
        'fev1_change_post_bd_percent': number('FEV1 change after bronchodilator, %'),
        'fev1_fvc_percent': number('FEV1/FVC pre-bronchodilator, %'),
        'dlco_percent_predicted': number('DLCO % predicted'),
        'dlco_measured': number('DLCO measured'),
        'dlco_predicted': number('DLCO predicted'),
        'dlco_interpretation': text('DLCO interpretation as written'),
        'dlco_hemoglobin_correction': number('Hemoglobin used to correct DLCO, g/dL'),
        'suitable_for_bronchoscopy': flag(
            'The report states the patient would tolerate bronchoscopic procedures or anesthesia'
        ),
        'suitability_evidence': text('Verbatim quote supporting it'),
        **CONTRAINDICATIONS,
    },
}
