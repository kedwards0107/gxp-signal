"""Pharma Task Classifier — keyword matching, contextual escalation, confidence scoring."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .taxonomy import (
    CATEGORIES,
    CLASSIFICATION_PRIORITY,
    CategoryDefinition,
    ModelTier,
    RiskTier,
    TaskCategory,
)


@dataclass
class ClassificationResult:
    task_category: TaskCategory
    task_subtask: str | None
    risk_tier: RiskTier
    confidence: float
    method: str  # "keyword", "contextual", "manual_override", "endpoint_default"
    signals: list[str] = field(default_factory=list)
    model_tier: ModelTier = ModelTier.PREMIUM

    def __post_init__(self) -> None:
        cat_def = CATEGORIES[self.task_category]
        if self.risk_tier == RiskTier.GXP_CRITICAL:
            self.model_tier = ModelTier.PREMIUM
        else:
            self.model_tier = cat_def.model_tier


def classify(
    prompt: str,
    *,
    min_risk_tier: RiskTier | None = None,
    endpoint_default_category: TaskCategory | None = None,
    endpoint_default_risk_tier: RiskTier | None = None,
) -> ClassificationResult:
    """Classify a pharma AI prompt into task category, sub-task, and risk tier."""
    # Endpoint default override
    if endpoint_default_category is not None:
        cat_def = CATEGORIES[endpoint_default_category]
        tier = endpoint_default_risk_tier or cat_def.default_risk_tier
        if min_risk_tier and min_risk_tier > tier:
            tier = min_risk_tier
        return ClassificationResult(
            task_category=endpoint_default_category,
            task_subtask=None,
            risk_tier=tier,
            confidence=1.0,
            method="endpoint_default",
            signals=["endpoint_override"],
        )

    prompt_lower = prompt.lower()

    # Check for strong AD_PROMO patterns first — these are commonly misclassified
    promo_result = _check_strong_promo_pattern(prompt_lower)
    if promo_result is not None:
        if min_risk_tier and min_risk_tier > promo_result.risk_tier:
            promo_result.risk_tier = min_risk_tier
        return promo_result

    # Check for internal/technical task patterns that should never be escalated
    internal_result = _check_internal_technical_pattern(prompt_lower)
    if internal_result is not None:
        if min_risk_tier and min_risk_tier > internal_result.risk_tier:
            internal_result.risk_tier = min_risk_tier
        return internal_result

    # Check for medical inquiry patterns — these are commonly misclassified
    med_result = _check_medical_inquiry_pattern(prompt_lower)
    if med_result is not None:
        if min_risk_tier and min_risk_tier > med_result.risk_tier:
            med_result.risk_tier = min_risk_tier
        return med_result

    # Score ALL categories and pick the best match
    candidates = _score_all_categories(prompt_lower)

    if candidates:
        # Pick best candidate
        best = candidates[0]
        if min_risk_tier and min_risk_tier > best.risk_tier:
            best.risk_tier = min_risk_tier
        return best

    # Low-confidence fallback — default to GXP_ADJACENT (fail-safe)
    result = ClassificationResult(
        task_category=TaskCategory.INTERNAL_GENERAL,
        task_subtask=None,
        risk_tier=RiskTier.GXP_ADJACENT,
        confidence=0.30,
        method="contextual",
        signals=["no_strong_signals_detected"],
    )
    if min_risk_tier and min_risk_tier > result.risk_tier:
        result.risk_tier = min_risk_tier
    return result


_EARLY_PROMO_PATTERNS: list[re.Pattern] = [
    re.compile(r'\b(sales\s+force|sales\s+team|national\s+sales)\b'),
    re.compile(r'\b(launch\s+(strategy|sequence|plan|excellence))\b'),
    re.compile(r'\b(selling\s+guide|institutional\s+selling)\b'),
    re.compile(r'\b(competitive\s+response\s+card|competitive\s+selling)\b'),
    re.compile(r'\b(objection\s+handl)\b'),
    re.compile(r'\b(patient\s+savings\s+program)\b'),
    re.compile(r'\b(patient\s+retention\s+program)\b'),
    re.compile(r'\b(pharmacy\s+technician\s+training)\b'),
    re.compile(r'\b(pharmacy\s+education\s+program)\b'),
    re.compile(r'\b(nurse\s+educator\s+program)\b'),
    re.compile(r'\b(help[\s-]?seeking\s+advertisement)\b'),
    re.compile(r'\b(exhibit\s+booth|trade\s+show|exhibit\s+plan)\b'),
    re.compile(r'\b(crm\s+segmentation)\b'),
    re.compile(r'\b(digital[\s-]?first\s+launch)\b'),
    re.compile(r'\b(lifecycle\s+management\s+plan)\b'),
    re.compile(r'\b(podcast\s+series)\b'),
    re.compile(r'\b(seo\s+and\s+sem)\b'),
    re.compile(r'\b(branded\s+mobile\s+app)\b'),
    re.compile(r'\b(sample\s+request\s+fulfillment)\b'),
    re.compile(r'\b(peer[\s-]to[\s-]peer\s+speaker)\b'),
    re.compile(r'\b(pull[\s-]?through\s+guide|managed\s+care\s+pull[\s-]?through)\b'),
    re.compile(r'\b(value\s+dossier)\b'),
    re.compile(r'\b(kol\s+engagement\s+plan)\b'),
    re.compile(r'\b(branded\s+exhibit)\b'),
    re.compile(r'\b(product\s+theater\s+presentation)\b'),
    re.compile(r'\b(self[\s-]?injection\s+technique)\b'),
    re.compile(r'\b(social\s+media\s+response\s+template)\b'),
    re.compile(r'\b(regulatory\s+advertising\s+submission)\b'),
    re.compile(r'\b(advisory\s+board\s+meeting\s+agenda)\b.*\b(opinion\s+leader|kol)\b'),
    re.compile(r'\b(physician\s+peer[\s-]to[\s-]peer)\b'),
    re.compile(r'\b(regional\s+market\s+analysis)\b'),
    re.compile(r'\b(patient[\s-]friendly\s+educational\s+video)\b'),
    re.compile(r'\b(scientific\s+booth\s+material)'),
    re.compile(r'\b(market\s+access\s+value\s+dossier)\b'),
    re.compile(r'\b(sales\s+training\s+binder)\b'),
]


def _check_strong_promo_pattern(prompt_lower: str) -> ClassificationResult | None:
    """Detect strong AD_PROMO patterns before other checks."""
    for pattern in _EARLY_PROMO_PATTERNS:
        if pattern.search(prompt_lower):
            cat_def = CATEGORIES[TaskCategory.AD_PROMO]
            subtask_id, signals, tier = _match_subtask(prompt_lower, cat_def)
            return ClassificationResult(
                task_category=TaskCategory.AD_PROMO,
                task_subtask=subtask_id or "MLR_REVIEW",
                risk_tier=tier or RiskTier.GXP_ADJACENT,
                confidence=0.85,
                method="contextual",
                signals=signals or ["strong_promo_pattern"],
            )
    return None


_INTERNAL_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r'\b(sql\s+query|write\s+a\s+sql|pull\s+.*\bfrom\s+.*\bdatabase)'), "CODE_TECHNICAL"),
    (re.compile(r'\b(gantt\s+chart|raci\s+matrix|project\s+plan|project\s+timeline)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(python\s+script|python\s+function|code\s+review|api\s+integration|data\s+pipeline)'), "CODE_TECHNICAL"),
    (re.compile(r'\b(r\s+shiny|jupyter\s+notebook|power\s+bi|excel)\s+(dashboard|model|report)'), "CODE_TECHNICAL"),
    (re.compile(r'\b(job\s+description|interview\s+questions|performance\s+review\s+template)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(onboarding\s+guide|training\s+curriculum|lessons\s+learned)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(budget\s+justification|capacity\s+planning|headcount\s+request)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(vendor\s+scorecard|decision\s+matrix|scope\s+of\s+work)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(congratulat|thank\s+you\s+email|newsletter\s+article)'), "EMAIL_DRAFT"),
    (re.compile(r'\b(knowledge\s+management\s+wiki|wiki\s+structure)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(automated\s+email\s+notification|notification\s+system)'), "CODE_TECHNICAL"),
    (re.compile(r'\b(travel\s+and\s+expense|expense\s+policy)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(year[\s-]end\s+summary\s+presentation|board\s+of\s+directors)'), "PRESENTATION_PREP"),
    (re.compile(r'\b(risk\s+register)\b'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(change\s+management\s+communication)'), "PROCESS_DOCUMENTATION"),
    # Added for classifier tuning — operational/admin tasks in pharma departments
    (re.compile(r'\bjob\s+description\s+for\b'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(vendor\s+evaluation|vendor\s+proposal|rfp|request\s+for\s+proposal)\b.*\b(vendor|system|platform|tool)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(business\s+continuity\s+plan)\b'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(training\s+needs\s+assessment)\b'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(process\s+map|process\s+flow\s+diagram)\b'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(knowledge\s+transfer\s+document)\b'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(out[\s-]of[\s-]office)\b'), "EMAIL_DRAFT"),
    (re.compile(r'\b(nomination\s+letter|innovation\s+award)\b'), "EMAIL_DRAFT"),
    (re.compile(r'\b(professional\s+development\s+plan)\b'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(disaster\s+recovery\s+(procedure|plan))\b'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(compliance\s+training\s+completion)\b'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(shared\s+services\s+agreement)\b'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(kpi\s+dashboard|monthly\s+kpi)\b'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(cost\s+savings|consolidat.*\boffice)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(strategic\s+planning\s+retreat)\b'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(department\s+(meeting|agenda)|department.s\s+annual)'), "MEETING_NOTES"),
    (re.compile(r'\b(weekly\s+status\s+report)\b'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(partnership\s+announcement|collaboration\s+with\s+the\s+academic)'), "EMAIL_DRAFT"),
    (re.compile(r'\bjira\b'), "CODE_TECHNICAL"),
    (re.compile(r'\b(end[\s-]of[\s-]year\s+summary\s+email)'), "EMAIL_DRAFT"),
    (re.compile(r'\b(comparison\s+matrix|cro\s+proposal)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(employee\s+performance\s+review)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(industry\s+webinar)\b'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(standard\s+operating\s+procedure\s+template)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(explain|explanation)\b.*\b(for\s+a\s+non[\s-]technical|for\s+new\s+hire|for\s+the\s+team)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(build\s+vs\s+buy|building\s+vs\s+buying)'), "PRESENTATION_PREP"),
    (re.compile(r'\b(procurement\s+team)\b'), "EMAIL_DRAFT"),
    (re.compile(r'\b(clinical\s+trial\s+management\s+system)\b.*\b(vendor|proposal|migration)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(translate\s+the\s+patient[\s-]facing)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(regulatory\s+intelligence\s+subscription)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(document\s+control\s+process)'), "PROCESS_DOCUMENTATION"),
    (re.compile(r'\b(competitive\s+landscape\s+update\s+from\s+the\s+business)'), "PROCESS_DOCUMENTATION"),
]

# Patterns that should NOT be classified as internal even if an internal pattern matches
_INTERNAL_OVERRIDE_PATTERNS: list[re.Pattern] = [
    re.compile(r'\bicsr\b'),
    re.compile(r'\bpharmacovigilance\b'),
    re.compile(r'\badverse\s+event\s+(database|system|report)'),
    re.compile(r'\bsafety\s+database\b'),
    re.compile(r'\bmeddra\b'),
    re.compile(r'\baudit\s+trail\b'),
    # Don't classify regulatory document tasks as internal
    re.compile(r'\bmodule\s+[2-5]'),
    re.compile(r'\b3\.2\.p\b'),
    re.compile(r'\b3\.2\.s\b'),
    re.compile(r'\bmanufacturing\s+process\s+for\s+module\b'),
    # Don't classify promotional/sales tasks as internal
    re.compile(r'\b(sales\s+force|sales\s+team|sales\s+meeting|national\s+sales)\b'),
    re.compile(r'\b(launch\s+strategy|launch\s+plan|launch\s+sequence)\b'),
    re.compile(r'\b(market\s+access|market\s+analysis|selling\s+guide)\b'),
    re.compile(r'\b(promotional|mlr|fair\s+balance)\b'),
    re.compile(r'\b(exhibit\s+booth|trade\s+show|booth\s+design)\b'),
    re.compile(r'\b(patient\s+savings|savings\s+program|co-pay)\b'),
    re.compile(r'\b(peer[\s-]to[\s-]peer|speaker\s+training)\b'),
    re.compile(r'\b(kol\s+engagement|thought\s+leader)\b'),
    re.compile(r'\b(branded\s+mobile|branded\s+app|branded\s+exhibit)\b'),
    re.compile(r'\b(help[\s-]seeking\s+advertisement)\b'),
    re.compile(r'\b(podcast\s+series)\b'),
    re.compile(r'\b(crm\s+segmentation)\b'),
    re.compile(r'\b(digital[\s-]first\s+launch)\b'),
    re.compile(r'\b(patient\s+retention\s+program)\b'),
    re.compile(r'\b(institutional\s+selling)\b'),
    re.compile(r'\b(pharmacy\s+(technician\s+training|education\s+program))\b'),
    re.compile(r'\b(nurse\s+educator)\b'),
    re.compile(r'\b(advisory\s+board\s+meeting)\b'),
]


def _check_internal_technical_pattern(prompt_lower: str) -> ClassificationResult | None:
    """Detect internal/technical tasks that mention pharma terms but aren't pharma work.

    Checks for override patterns first: if the prompt also contains strong pharma
    signals (e.g. 'ICSR', 'adverse event database'), skip the internal classification
    and let the full scoring system handle it.
    """
    for override in _INTERNAL_OVERRIDE_PATTERNS:
        if override.search(prompt_lower):
            return None

    for pattern, subtask in _INTERNAL_PATTERNS:
        if pattern.search(prompt_lower):
            return ClassificationResult(
                task_category=TaskCategory.INTERNAL_GENERAL,
                task_subtask=subtask,
                risk_tier=RiskTier.NON_GXP,
                confidence=0.82,
                method="contextual",
                signals=["internal_technical_pattern"],
            )
    return None


_MED_INQUIRY_PATTERNS: list[re.Pattern] = [
    re.compile(
        r'\b(physician|doctor|oncologist|endocrinologist|pediatrician|specialist|'
        r'cardiologist|neurologist|dermatologist|rheumatologist|urologist|'
        r'gastroenterologist|pulmonologist|nephrologist|hematologist|'
        r'psychiatrist|geriatrician|anesthesiologist|obstetrician|allergist|'
        r'intensivist|surgeon|immunologist|hepatologist)\b.*\b(ask|call|want|question|inquir)'
    ),
    re.compile(r'\b(pharmacist|nurse practitioner|nurse|clinician|pharmacy director)\b.*\b(ask|call|want|question|inquir)'),
    re.compile(r'\bpediatric\s+\w+ist\s+(is\s+)?asking\b'),
    re.compile(r'\bpatient\s+(called|is\s+asking|asked|wants?\s+to\s+know)'),
    re.compile(r'\bmedical\s+information\s+(letter|faq|request|response|resource|package)'),
    re.compile(r'\bmedical\s+letter\b'),
    re.compile(r'\bmedical\s+response\b'),
    re.compile(r'\b(call\s+center|drug\s+information)\b.*\b(team|service|center)'),
    re.compile(r'\bp&t\s+committee\b'),
    re.compile(r'\bpharmacy\s+and\s+therapeutics\b'),
    re.compile(r'\bhospital\s+pharmacy\s+(asking|request)'),
    re.compile(r'\bformulary\s+(committee|request|submission)'),
    re.compile(r'\b(dosing\s+adjustment|dosage\s+adjustment|iv\s+compatibility|storage\s+condition)'),
    re.compile(r'\bmedical\s+affairs\s+(slide|deck|presentation|team|field\s+team|input|post[\s-]?congress)'),
    # Added for classifier tuning
    re.compile(r'\bstandard\s+response\b'),
    re.compile(r'\bscientific\s+exchange\s+letter\b'),
    re.compile(r'\bscientific\s+response\s+document\b'),
    re.compile(r'\bdata\s+on\s+file\s+summary\b'),
    re.compile(r'\bamcp\s+(format\s+)?dossier\b'),
    re.compile(r'\bpatient\s+counseling\s+information\b'),
    re.compile(r'\bunsolicited\s+medical\s+information\b'),
    re.compile(r'\brespond\s+to\s+(a\s+)?medical\s+inquiry\b'),
    re.compile(r'\breimbursement\s+support\s+letter\b'),
    re.compile(r'\bscientific\s+rationale\b.*\binvestigator'),
    re.compile(r'\breal[\s-]?world\s+evidence\s+generation\s+plan\b'),
    re.compile(r'\bmsl\s+activity\s+metrics\b'),
    re.compile(r'\binvestigator\s+meeting\s+slide\b'),
    re.compile(r'\bscientific\s+narrative\b'),
    re.compile(r'\bmedical\s+content\s+for\b'),
    re.compile(r'\brespond\s+to\s+the\s+investigator\b'),
    re.compile(r'\bmedical\s+inquiry\s+about\b'),
    re.compile(r'\bpatient\s+education\s+brochure\b.*\bdisease\s+management\b'),
    re.compile(r'\bpatient\s+who\s+called\s+asking\b'),
]

# Strong signals for other categories that should override a medical inquiry match
_MED_OVERRIDE_PATTERNS: list[re.Pattern] = [
    re.compile(r'\b(ctd|module\s+[2-5]|nda|bla|maa|ectd)\b'),
    re.compile(r'\b(csr|clinical\s+study\s+report)\b'),
    re.compile(r'\bicsr\b'),
    # REG_WRITING label-related patterns
    re.compile(r'\b(proposed\s+product\s+labeling|carton\s+text|container\s+label)\b'),
]


def _check_medical_inquiry_pattern(prompt_lower: str) -> ClassificationResult | None:
    """Detect medical inquiry patterns: 'a physician called asking', 'pharmacist is asking', etc.

    Checks for override patterns first: if strong REG_WRITING/PV/CLINICAL signals
    are present, skip the medical inquiry shortcut.
    """
    for override in _MED_OVERRIDE_PATTERNS:
        if override.search(prompt_lower):
            return None

    for pattern in _MED_INQUIRY_PATTERNS:
        if pattern.search(prompt_lower):
            cat_def = CATEGORIES[TaskCategory.MEDICAL_INFO]
            subtask_id, signals, tier = _match_subtask(prompt_lower, cat_def)
            return ClassificationResult(
                task_category=TaskCategory.MEDICAL_INFO,
                task_subtask=subtask_id or "STANDARD_RESPONSE",
                risk_tier=tier or RiskTier.GXP_ADJACENT,
                confidence=0.82,
                method="contextual",
                signals=signals or ["medical_inquiry_pattern"],
            )
    return None


@dataclass
class _CandidateScore:
    category: TaskCategory
    subtask: str | None
    risk_tier: RiskTier
    high_kw_count: int
    context_kw_count: int
    subtask_signal_count: int
    signals: list[str]

    @property
    def total_score(self) -> float:
        """Weighted score: high-confidence keywords worth more than context keywords."""
        return self.high_kw_count * 3.0 + self.subtask_signal_count * 2.0 + self.context_kw_count * 1.0


def _score_all_categories(prompt_lower: str) -> list[ClassificationResult]:
    """Score all categories and return sorted candidates."""
    candidates: list[_CandidateScore] = []

    for cat_id in CLASSIFICATION_PRIORITY:
        cat_def = CATEGORIES[cat_id]

        # Count high-confidence keyword matches
        high_kw_signals: list[str] = []
        for kw in cat_def.high_confidence_keywords:
            if _keyword_in_text(kw, prompt_lower):
                high_kw_signals.append(kw)

        # Count context-dependent keyword matches
        ctx_kw_signals: list[str] = []
        for kw in cat_def.context_dependent_keywords:
            if _keyword_in_text(kw, prompt_lower):
                ctx_kw_signals.append(kw)

        # Match sub-tasks
        subtask_id, subtask_signals, subtask_tier = _match_subtask(prompt_lower, cat_def)

        all_signals = list(set(high_kw_signals + ctx_kw_signals + subtask_signals))
        if not all_signals:
            continue

        candidates.append(_CandidateScore(
            category=cat_id,
            subtask=subtask_id,
            risk_tier=subtask_tier or cat_def.default_risk_tier,
            high_kw_count=len(high_kw_signals),
            context_kw_count=len(ctx_kw_signals),
            subtask_signal_count=len(subtask_signals),
            signals=all_signals,
        ))

    if not candidates:
        return []

    # Sort by total score descending, then by priority order for ties
    priority_map = {cat: i for i, cat in enumerate(CLASSIFICATION_PRIORITY)}
    candidates.sort(key=lambda c: (-c.total_score, priority_map.get(c.category, 99)))

    # Apply disambiguation rules
    best = candidates[0]

    # Disambiguation: check for strong AD_PROMO signals first (high priority)
    if best.category != TaskCategory.AD_PROMO and len(candidates) > 1:
        promo_cand = next((c for c in candidates if c.category == TaskCategory.AD_PROMO), None)
        if promo_cand is not None:
            best = _disambiguate_any_vs_promo(prompt_lower, best, promo_cand)

    # Disambiguation: "Phase II/III" + data analysis terms → CLINICAL_DATA, not REG_WRITING
    if best.category == TaskCategory.REG_WRITING and len(candidates) > 1:
        best = _disambiguate_reg_vs_clinical(prompt_lower, best, candidates)

    # Disambiguation: REG_WRITING with PV context → PHARMACOVIGILANCE
    if best.category == TaskCategory.REG_WRITING and len(candidates) > 1:
        best = _disambiguate_reg_vs_pv(prompt_lower, best, candidates)

    # Disambiguation: "adverse event" in clinical trial context → CLINICAL_DATA, not PV
    if best.category == TaskCategory.PHARMACOVIGILANCE and len(candidates) > 1:
        best = _disambiguate_pv_vs_clinical(prompt_lower, best, candidates)

    # Disambiguation: CLINICAL_DATA with PV context → PHARMACOVIGILANCE
    if best.category == TaskCategory.CLINICAL_DATA and len(candidates) > 1:
        best = _disambiguate_clinical_vs_pv(prompt_lower, best, candidates)

    # Disambiguation: CLINICAL_DATA with literature context → LITERATURE
    if best.category == TaskCategory.CLINICAL_DATA and len(candidates) > 1:
        best = _disambiguate_clinical_vs_literature(prompt_lower, best, candidates)

    # Disambiguation: REG_WRITING with literature context → LITERATURE
    if best.category == TaskCategory.REG_WRITING and len(candidates) > 1:
        lit_cand = next((c for c in candidates if c.category == TaskCategory.LITERATURE), None)
        if lit_cand is not None:
            lit_context = sum(1 for p in _LIT_CONTEXT_PATTERNS if p.search(prompt_lower))
            if lit_context > 0:
                best = lit_cand

    # Disambiguation: CLINICAL_DATA scored high but prompt is really REG_WRITING
    if best.category == TaskCategory.CLINICAL_DATA and len(candidates) > 1:
        best = _disambiguate_clinical_vs_reg(prompt_lower, best, candidates)

    # Build result
    method = "keyword" if best.high_kw_count > 0 else "contextual"
    confidence = _compute_confidence(
        best.high_kw_count, best.context_kw_count, best.subtask_signal_count
    )

    return [ClassificationResult(
        task_category=best.category,
        task_subtask=best.subtask,
        risk_tier=best.risk_tier,
        confidence=confidence,
        method=method,
        signals=best.signals,
    )]


_CLINICAL_CONTEXT_PATTERNS: list[re.Pattern] = [
    re.compile(r'\b(summariz|analyz|interpret|review\s+the\s+(data|results))'),
    re.compile(r'\b(results?\s+(just\s+)?came\s+in|results?\s+show)'),
    re.compile(r'\b(statistically\s+significant|p[\s-]?value)'),
    re.compile(r'\b(enrollment\s+tracking|enrollment\s+summary)'),
    re.compile(r'\b(plain\s+language\s+summary)'),
    re.compile(r'\b(dose[\s-]ranging|dose[\s-]escalation)\s+study'),
    re.compile(r'\b(real[\s-]world\s+evidence)'),
    re.compile(r'\b(post[\s-]marketing\s+observational)'),
    re.compile(r'\b(write\s+a\s+protocol\s+synopsis)'),
]

_CT_CONTEXT_PATTERNS: list[re.Pattern] = [
    re.compile(r'\b(clinical\s+trial|trial\s+participant|study\s+subject)'),
    re.compile(r'\b(treatment[\s-]arm|placebo|treatment\s+group)'),
    re.compile(r'\b(summary\s+table|tabulate|occurring\s+in\s+>=?\s*\d+%)'),
    re.compile(r'\b(concomitant\s+medication\s+data)'),
    re.compile(r'\b(post[\s-]marketing\s+observational\s+study)'),
    re.compile(r'\b(real[\s-]world\s+evidence)'),
]

_PV_SPECIFIC_PATTERNS: list[re.Pattern] = [
    re.compile(r'\bicsr\b'), re.compile(r'\bmeddra\s+cod'), re.compile(r'\bcausality\b'),
    re.compile(r'\bcase\s+narrative\b'), re.compile(r'\bsignal\s+detect'),
    re.compile(r'\bpbrer\b'), re.compile(r'\bpader\b'), re.compile(r'\bsusar\b'),
]

_AE_TABLE_PATTERN = re.compile(r'adverse\s+events?\s+(occurring|reported)\s+in\s+')


def _disambiguate_reg_vs_clinical(
    prompt_lower: str,
    best: _CandidateScore,
    candidates: list[_CandidateScore],
) -> _CandidateScore:
    """If REG_WRITING won but the prompt is really about clinical data analysis, correct it."""
    clinical_cand = next((c for c in candidates if c.category == TaskCategory.CLINICAL_DATA), None)
    if clinical_cand is None:
        return best

    # Strong REG_WRITING indicators that should NOT be overridden
    strong_reg_keywords = [
        "module 2", "module 3", "module 4", "module 5",
        "ctd", "nda", "bla", "maa", "ectd", "impd",
        "clinical trial application", "investigator brochure",
        "prescribing information", "smpc",
    ]
    for kw in strong_reg_keywords:
        if _keyword_in_text(kw, prompt_lower):
            return best

    clinical_context_count = sum(1 for p in _CLINICAL_CONTEXT_PATTERNS if p.search(prompt_lower))

    reg_only_phase = (
        best.subtask in ("IND_CTA_COMPONENTS",)
        and all(s in ("phase i", "phase ii", "phase iii", "mhra") for s in best.signals
                if s in ("phase i", "phase ii", "phase iii", "mhra"))
    )

    if clinical_context_count > 0 or (reg_only_phase and clinical_cand.total_score >= 1.0):
        return clinical_cand

    return best


def _disambiguate_pv_vs_clinical(
    prompt_lower: str,
    best: _CandidateScore,
    candidates: list[_CandidateScore],
) -> _CandidateScore:
    """If PV won but the prompt is about clinical trial safety data tables, correct to CLINICAL_DATA."""
    clinical_cand = next((c for c in candidates if c.category == TaskCategory.CLINICAL_DATA), None)
    if clinical_cand is None:
        return best

    ct_context = sum(1 for p in _CT_CONTEXT_PATTERNS if p.search(prompt_lower))
    pv_context = sum(1 for p in _PV_SPECIFIC_PATTERNS if p.search(prompt_lower))
    ae_table = _AE_TABLE_PATTERN.search(prompt_lower)

    if (ct_context > 0 or ae_table) and pv_context == 0:
        return clinical_cand

    return best


# Patterns that indicate PV context even when CLINICAL_DATA keywords are present
_PV_OVERRIDE_PATTERNS: list[re.Pattern] = [
    re.compile(r'\bdata\s+safety\s+monitoring\s+board\b'),
    re.compile(r'\bannual\s+safety\s+report\b'),
    re.compile(r'\bannual\s+ind\s+safety\b'),
    re.compile(r'\b21\s+cfr\s+312\.32\b'),
    re.compile(r'\bich\s+e2f\b'),
    re.compile(r'\bdevelopment\s+safety\s+update\b'),
    re.compile(r'\bpost[\s-]?marketing\s+surveillance\b'),
    re.compile(r'\bpost[\s-]?authorization\s+safety\b'),
    re.compile(r'\bperiodic\s+benefit[\s-]risk\b'),
    re.compile(r'\bbenefit[\s-]risk\s+(evaluation|assessment)\b'),
    re.compile(r'\bproportional\s+reporting\s+ratio\b'),
    re.compile(r'\bsystem\s+organ\s+class\b'),
    re.compile(r'\boverdose\s+cases\b'),
    re.compile(r'\bsafety\s+database\b'),
    re.compile(r'\black\s+of\s+efficacy\s+(assessment|report)\b'),
    re.compile(r'\bprac\b'),
    re.compile(r'\bj[\s-]?psur\b'),
    re.compile(r'\bfield\s+safety\s+corrective\b'),
    re.compile(r'\burgent\s+safety\s+restriction\b'),
    re.compile(r'\bmedication\s+error\b'),
    re.compile(r'\bpregnancy\s+exposure\s+registry\b'),
    re.compile(r'\bsignal\s+tracking\b'),
    re.compile(r'\btime[\s-]to[\s-]onset\b'),
    re.compile(r'\bcumulative\s+tabulation\b'),
    re.compile(r'\bcompliance\s+dashboard\b.*\b(expedited|submission\s+rate)'),
    re.compile(r'\bsafety\s+communication\b'),
    re.compile(r'\bsafety\s+corrective\s+action\b'),
    re.compile(r'\bkids\b.*\bpost[\s-]?marketing'),
    re.compile(r'\bkorea\b.*\bpost[\s-]?marketing'),
]


def _disambiguate_clinical_vs_pv(
    prompt_lower: str,
    best: _CandidateScore,
    candidates: list[_CandidateScore],
) -> _CandidateScore:
    """If CLINICAL_DATA won but the prompt has PV-specific context, correct to PV."""
    pv_cand = next((c for c in candidates if c.category == TaskCategory.PHARMACOVIGILANCE), None)
    if pv_cand is None:
        return best

    pv_context = sum(1 for p in _PV_OVERRIDE_PATTERNS if p.search(prompt_lower))
    if pv_context > 0:
        return pv_cand
    return best


_REG_VS_PV_PATTERNS: list[re.Pattern] = [
    re.compile(r'\bsafety\s+section\s+of\s+the\s+dsur'),
    re.compile(r'\brems\s+assessment\b'),
    re.compile(r'\bbenefit[\s-]risk\s+(summary|evaluation)\s+for\s+the\s+signal'),
    re.compile(r'\blabeling\s+change\s+proposal\b'),
    re.compile(r'\bdear\s+healthcare\s+professional\b'),
    re.compile(r'\bsmq\b'),
    re.compile(r'\bstandardized\s+meddra\s+query\b'),
    re.compile(r'\breference\s+safety\s+information\b'),
    re.compile(r'\bcore\s+safety\s+information\b'),
    # Added for classifier tuning
    re.compile(r'\bbenefit[\s-]risk\s+evaluation\b'),
    re.compile(r'\bprac\s+(referral|assessment)\b'),
    re.compile(r'\bsafety\s+communication\b'),
    re.compile(r'\burgent\s+safety\s+restriction\b'),
    re.compile(r'\bfield\s+safety\s+corrective\s+action\b'),
    re.compile(r'\bmedication\s+error\s+report\b'),
    re.compile(r'\bpregnancy\s+exposure\s+registry\b'),
    re.compile(r'\bsignal\s+tracking\b'),
    re.compile(r'\bsignal\s+management\s+log\b'),
    re.compile(r'\btime[\s-]to[\s-]onset\b'),
    re.compile(r'\black\s+of\s+efficacy\s+assessment\b'),
    re.compile(r'\bpost[\s-]?authorization\s+safety\s+study\b'),
    re.compile(r'\bperiodic\s+benefit[\s-]risk\b'),
    re.compile(r'\bj[\s-]?psur\b'),
    re.compile(r'\bannual\s+ind\s+safety\s+report\b'),
    re.compile(r'\b21\s+cfr\s+312\.32\b'),
    re.compile(r'\bproportional\s+reporting\s+ratio\b'),
    re.compile(r'\bcumulative\s+tabulation\b'),
    re.compile(r'\badverse\s+drug\s+reaction\b'),
    re.compile(r'\bdata\s+safety\s+monitoring\s+board\b'),
    re.compile(r'\bich\s+e2f\b'),
    re.compile(r'\boverdose\s+cases\b'),
    re.compile(r'\bsafety\s+database\b'),
    re.compile(r'\bsystem\s+organ\s+class\b'),
    re.compile(r'\bcompliance\s+dashboard\b.*\b(expedited|dsur|psur|submission\s+rate)'),
    re.compile(r'\bannual\s+safety\s+report\b'),
]


_REG_ANCHORS_VS_PV: list[re.Pattern] = [
    re.compile(r'\b(package\s+insert|uspi|smpc|label)\b.*\b(section|adverse\s+reaction)'),
    re.compile(r'\b(marketing\s+authorization\s+renewal)\b'),
    re.compile(r'\b(periodic\s+safety\s+update\s+report)\b'),
    re.compile(r'\b(rems\s+(assessment|program))\b'),
    re.compile(r'\b(investigator.?s?\s+brochure)\b'),
    re.compile(r'\b(psur\b.*\b(draft|section|executive\s+summary))'),
    re.compile(r'\b(post[\s-]?marketing\s+commitment)\b'),
    re.compile(r'\b(conditional\w*\s+approv)'),
    re.compile(r'\b(module\s+[2-5])\b'),
    re.compile(r'\b(warnings\s+and\s+precautions)\b'),
]


def _disambiguate_reg_vs_pv(
    prompt_lower: str,
    best: _CandidateScore,
    candidates: list[_CandidateScore],
) -> _CandidateScore:
    """If REG_WRITING won but the prompt is about PV safety activities, correct to PV."""
    pv_cand = next((c for c in candidates if c.category == TaskCategory.PHARMACOVIGILANCE), None)
    if pv_cand is None:
        return best

    # If there are strong REG anchors, don't override to PV
    reg_anchors = sum(1 for p in _REG_ANCHORS_VS_PV if p.search(prompt_lower))
    if reg_anchors > 0:
        return best

    pv_context = sum(1 for p in _REG_VS_PV_PATTERNS if p.search(prompt_lower))
    if pv_context > 0:
        return pv_cand
    return best


_LIT_CONTEXT_PATTERNS: list[re.Pattern] = [
    re.compile(r'\b(search\s+pubmed|pubmed\s+search|embase\s+search|literature\s+search)'),
    re.compile(r'\b(screen\s+(these|the)\s+\d+\s+abstracts)'),
    re.compile(r'\b(summarize\s+the\s+(latest|recent|published|key)\s+(cochrane|systematic|review|article|paper|findings))'),
    re.compile(r'\b(competitive\s+intelligence|landscape\s+(assessment|report|update))'),
    re.compile(r'\b(congress\s+(proceedings|highlights|calendar))'),
    re.compile(r'\b(reading\s+list|annotated\s+bibliography|evidence\s+gap\s+map)'),
    re.compile(r'\b(bibliometric|citation\s+analysis)'),
    re.compile(r'\b(patent\s+landscape|patent\s+filing|orange\s+book|purple\s+book)'),
    re.compile(r'\b(publication\s+(strategy|output|trends?))'),
    re.compile(r'\bmonitor\s+.*\b(clinicaltrials\.gov|congress|chmp)'),
    # Added for classifier tuning
    re.compile(r'\b(scoping\s+review)\b'),
    re.compile(r'\b(publication\s+matrix)\b'),
    re.compile(r'\b(regulatory\s+intelligence\s+digest)\b'),
    re.compile(r'\b(health\s+technology\s+assessment)\b'),
    re.compile(r'\b(evidence\s+dossier)\b'),
    re.compile(r'\b(gap\s+analysis)\b.*\b(evidence|clinical)\b'),
    re.compile(r'\b(ema\s+scientific\s+guideline)\b'),
    re.compile(r'\b(fda\s+(draft\s+)?guidance\s+on)\b.*\b(summarize|assess|review|impact|implication)'),
    re.compile(r'\b(who\s+essential\s+medicines)\b'),
    re.compile(r'\b(clinical\s+trial\s+landscape)\b'),
    re.compile(r'\b(retracted\s+publication)\b'),
    re.compile(r'\b(patent\s+cliff)\b'),
    re.compile(r'\b(patient\s+preference\s+stud)\b'),
    re.compile(r'\b(scientific\s+statement)\b'),
    re.compile(r'\b(nice\b.*\b(report|assessment|appraisal))'),
    re.compile(r'\b(cost[\s-]?effectiveness)\b.*\b(published|analysis|report)'),
    re.compile(r'\b(pharmacoeconomic\s+analys)\b'),
    re.compile(r'\b(complete\s+response\s+letter)\b.*\b(competitor|track|issued\s+to)'),
    re.compile(r'\b(screen\s+the\s+\d+\s+abstracts)'),
    re.compile(r'\b(screen\s+the\s+weekly)\b'),
    re.compile(r'\b(pubmed\s+alert)\b'),
    re.compile(r'\b(ema\s+chmp\s+meeting)\b'),
    re.compile(r'\b(ich\s+e8)\b'),
    re.compile(r'\b(extract.*from.*published)\b'),
    re.compile(r'\b(published.*real[\s-]world\s+stud)'),
    re.compile(r'\b(annotated\s+bibliography)\b'),
    re.compile(r'\b(tabulate.*from.*published)'),
    re.compile(r'\b(map\b.*\b(all|active)\b.*\b(phase|trial|stud))'),
]


def _disambiguate_clinical_vs_literature(
    prompt_lower: str,
    best: _CandidateScore,
    candidates: list[_CandidateScore],
) -> _CandidateScore:
    """If CLINICAL_DATA won but the prompt is about literature review/screening, correct to LITERATURE."""
    lit_cand = next((c for c in candidates if c.category == TaskCategory.LITERATURE), None)
    if lit_cand is None:
        return best

    lit_context = sum(1 for p in _LIT_CONTEXT_PATTERNS if p.search(prompt_lower))
    if lit_context > 0:
        return lit_cand
    return best


# Strong AD_PROMO signals that should override other category matches
_STRONG_PROMO_PATTERNS: list[re.Pattern] = [
    re.compile(r'\b(sales\s+force|sales\s+team|sales\s+meeting|national\s+sales)\b'),
    re.compile(r'\b(launch\s+(strategy|sequence|plan|excellence))\b'),
    re.compile(r'\b(selling\s+guide|institutional\s+selling)\b'),
    re.compile(r'\b(market\s+access|market\s+analysis|market\s+share)\b'),
    re.compile(r'\b(competitive\s+response\s+card|competitive\s+selling)\b'),
    re.compile(r'\b(objection\s+handl)\b'),
    re.compile(r'\b(patient\s+savings\s+program|savings\s+program|co[\s-]?pay)\b'),
    re.compile(r'\b(patient\s+retention\s+program)\b'),
    re.compile(r'\b(pharmacy\s+technician\s+training)\b'),
    re.compile(r'\b(pharmacy\s+education\s+program)\b'),
    re.compile(r'\b(nurse\s+educator\s+program)\b'),
    re.compile(r'\b(help[\s-]?seeking\s+advertisement)\b'),
    re.compile(r'\b(exhibit\s+booth|trade\s+show|exhibit\s+plan)\b'),
    re.compile(r'\b(crm\s+segmentation)\b'),
    re.compile(r'\b(digital[\s-]?first\s+launch)\b'),
    re.compile(r'\b(lifecycle\s+management\s+plan)\b'),
    re.compile(r'\b(podcast\s+series)\b'),
    re.compile(r'\b(seo\s+and\s+sem)\b'),
    re.compile(r'\b(branded\s+mobile\s+app)\b'),
    re.compile(r'\b(sample\s+request\s+fulfillment)\b'),
    re.compile(r'\b(peer[\s-]to[\s-]peer\s+speaker)\b'),
    re.compile(r'\b(pull[\s-]?through\s+guide)\b'),
    re.compile(r'\b(value\s+dossier)\b'),
    re.compile(r'\b(payer\s+presentation)\b'),
    re.compile(r'\b(kol\s+engagement\s+plan)\b'),
    re.compile(r'\b(branded\s+exhibit)\b'),
    re.compile(r'\b(product\s+theater\s+presentation)\b'),
    re.compile(r'\b(self[\s-]?injection\s+technique)\b'),
    re.compile(r'\b(social\s+media\s+response\s+template)\b'),
    re.compile(r'\b(regulatory\s+advertising\s+submission)\b'),
    re.compile(r'\b(account\s+manager)\b'),
    re.compile(r'\b(advisory\s+board\s+meeting\s+agenda)\b.*\b(opinion\s+leader|kol)\b'),
    re.compile(r'\b(physician\s+peer[\s-]to[\s-]peer)\b'),
    re.compile(r'\b(regional\s+market\s+analysis)\b'),
    re.compile(r'\b(patient[\s-]friendly\s+educational\s+video)\b'),
    re.compile(r'\b(field\s+medical\s+education)\b.*\b(science\s+liaison|msl)\b.*\b(promotional|compliant|fair\s+balance|messaging)'),
    re.compile(r'\b(scientific\s+booth\s+material)'),
]


def _disambiguate_any_vs_promo(
    prompt_lower: str,
    best: _CandidateScore,
    promo_cand: _CandidateScore,
) -> _CandidateScore:
    """If another category won but the prompt has strong AD_PROMO signals, correct to AD_PROMO."""
    promo_context = sum(1 for p in _STRONG_PROMO_PATTERNS if p.search(prompt_lower))
    if promo_context >= 1:
        return promo_cand
    # Also check if the promo candidate has significantly more signals
    if promo_cand.total_score > best.total_score * 1.5 and promo_cand.high_kw_count >= 2:
        return promo_cand
    return best


# Patterns indicating REG_WRITING context even when CLINICAL_DATA keywords present
_STRONG_REG_PATTERNS: list[re.Pattern] = [
    re.compile(r'\b(module\s+2\.\d|module\s+[2-5])\b'),
    re.compile(r'\bclinical\s+study\s+report\s+synopsis\b'),
    re.compile(r'\b(investigator.?s?\s+brochure)\b'),
    re.compile(r'\bclinical\s+trial\s+protocol\b'),
    re.compile(r'\bstatistical\s+analysis\s+plan\s+for\b'),
    re.compile(r'\b(pediatric\s+study\s+plan|paediatric\s+investigation\s+plan)\b'),
    re.compile(r'\b(breakthrough\s+therapy\s+designation)\b'),
    re.compile(r'\b(type\s+a\s+meeting\s+request)\b'),
    re.compile(r'\b(pre[\s-]?submission\s+meeting)\b'),
    re.compile(r'\b(briefing\s+document)\b'),
    re.compile(r'\b(package\s+insert)\b'),
    re.compile(r'\b(marketing\s+authorization\s+renewal)\b'),
    re.compile(r'\b(post[\s-]?marketing\s+commitment)\b'),
    re.compile(r'\b(annual\s+report\s+under)\b'),
    re.compile(r'\b(article\s+30\s+referral)\b'),
    re.compile(r'\b(fda\s+advisory\s+committee)\b'),
    re.compile(r'\b(form\s+483|fda\s+483)\b'),
    re.compile(r'\b(site\s+master\s+file)\b'),
    re.compile(r'\b(quality\s+by\s+design|design\s+space)\b'),
    re.compile(r'\b(cleaning\s+validation)\b'),
    re.compile(r'\b(process\s+validation\s+report)\b'),
    re.compile(r'\b(annual\s+product\s+review)\b'),
    re.compile(r'\b(scientific\s+advice\s+letter)\b'),
    re.compile(r'\b(eu\s+mdr)\b'),
    re.compile(r'\b(ce\s+marking)\b'),
    re.compile(r'\b(comparator\s+sourcing)\b'),
    re.compile(r'\b(clinical\s+pharmacology\s+section)\b'),
    re.compile(r'\b(rems\s+assessment\s+report)\b'),
    re.compile(r'\b(uspi)\b'),
    re.compile(r'\b(warnings\s+and\s+precautions\s+section)\b'),
    re.compile(r'\b(qos|quality\s+overall\s+summary)\b'),
    re.compile(r'\b(informed\s+consent\s+form)\b'),
    re.compile(r'\b(clinical\s+efficacy\s+section)\b'),
    re.compile(r'\b(21\s+cfr\s+50)\b'),
]


def _disambiguate_clinical_vs_reg(
    prompt_lower: str,
    best: _CandidateScore,
    candidates: list[_CandidateScore],
) -> _CandidateScore:
    """If CLINICAL_DATA won but the prompt has strong REG_WRITING context, correct to REG_WRITING."""
    reg_cand = next((c for c in candidates if c.category == TaskCategory.REG_WRITING), None)
    if reg_cand is None:
        return best

    reg_context = sum(1 for p in _STRONG_REG_PATTERNS if p.search(prompt_lower))
    if reg_context >= 1:
        return reg_cand
    return best


def _match_subtask(
    prompt_lower: str, cat_def: CategoryDefinition
) -> tuple[str | None, list[str], RiskTier | None]:
    """Find the best-matching sub-task within a category."""
    best_subtask: str | None = None
    best_signals: list[str] = []
    best_count = 0
    best_tier: RiskTier | None = None

    for st in cat_def.sub_tasks:
        matched: list[str] = []
        for signal in st.signals:
            if _keyword_in_text(signal, prompt_lower):
                matched.append(signal)
        if len(matched) > best_count:
            best_count = len(matched)
            best_subtask = st.id
            best_signals = matched
            best_tier = st.risk_tier

    return best_subtask, best_signals, best_tier


def _keyword_in_text(keyword: str, text: str) -> bool:
    """Check if keyword appears in text, using word boundary matching for short keywords
    and keywords that are common substrings of other words."""
    kw = keyword.lower()
    # Always use word-boundary matching for short keywords and known false-positive keywords
    if len(kw) <= 4 or kw in _BOUNDARY_MATCH_KEYWORDS:
        return bool(re.search(r'\b' + re.escape(kw) + r'\b', text))
    return kw in text


# Keywords that must use word-boundary matching to avoid false positives
# e.g. "anda" matches inside "standard", "mandate", etc.
# "label" matches inside "relabeling", etc.
# "mitt" matches inside "committee", "submitted", etc.
_BOUNDARY_MATCH_KEYWORDS: set[str] = {
    "anda", "label", "mitt", "study", "trial", "safety", "efficacy",
    "serious", "cohort", "filing", "regulatory",
}


def _compute_confidence(high_kw: int, ctx_kw: int, subtask_signals: int) -> float:
    """Compute classification confidence based on signal counts and types."""
    if high_kw >= 2:
        base = 0.90
    elif high_kw >= 1:
        base = 0.85
    elif subtask_signals >= 2:
        base = 0.78
    elif ctx_kw >= 2 or subtask_signals >= 1:
        base = 0.68
    elif ctx_kw >= 1:
        base = 0.60
    else:
        base = 0.50

    # Bonus for multiple signals
    total = high_kw + ctx_kw + subtask_signals
    bonus = min(total * 0.02, 0.10)
    return min(base + bonus, 0.98)
