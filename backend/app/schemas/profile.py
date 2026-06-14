"""Schema autorevole del LearningProfile finale.

Riproduce esattamente lo schema JSON di SKILL.md.example (sezione "Dati strutturati").
È l'output del passo 1 della pipeline F5 (Opus) e l'input del passo 2 (generazione narrativa).

Tutti i campi sono in italiano per coerenza con il JSON pubblicato nel SKILL.md.
"""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.enums import (
    ApproachTendency,
    Confidence,
    GoalOrientation,
    InterviewQuality,
    Level,
    MindsetBelief,
)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Context(StrictModel):
    level: Level
    hours_per_week: int = Field(..., ge=0, le=168)
    distribution: str


class Misconception(StrictModel):
    topic: str
    what_user_believes: str
    likely_reality: str
    confidence: Confidence


class PriorKnowledge(StrictModel):
    summary: str
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    misconceptions: list[Misconception] = Field(default_factory=list)
    confidence: Confidence


class Metacognition(StrictModel):
    monitoring: str
    monitoring_accuracy: Confidence
    planning: str
    reflection: str
    confidence: Confidence


class StudyStrategies(StrictModel):
    currently_used: list[str] = Field(default_factory=list)
    rereading_proportion: int = Field(..., ge=0, le=10)
    retrieval_practice: str
    spaced_practice: str
    interleaving: str
    high_impact_gaps: list[str] = Field(default_factory=list)
    confidence: Confidence


class Motivation(StrictModel):
    predominant_type: str
    """Stringa libera che può combinare tipi (es. 'identificata con elementi di introiezione').
    Il valore è validato semanticamente dal passo 1 di F5, non dal Literal."""

    narrative_description: str
    autonomy_satisfaction: Confidence
    competence_satisfaction: Confidence
    relatedness_satisfaction: Confidence
    fragility_signals: list[str] = Field(default_factory=list)
    recovery_patterns: list[str] = Field(default_factory=list)
    confidence: Confidence


class CognitiveLoad(StrictModel):
    attention_span_minutes: int = Field(..., ge=0, le=240)
    overload_signals: list[str] = Field(default_factory=list)
    preferred_chunk_size: str
    recovery_time: str
    confidence: Confidence


class Conscientiousness(StrictModel):
    organization_system: str
    consistency: Confidence
    planning_followthrough: str
    boredom_management: str
    confidence: Confidence


class Approach(StrictModel):
    tendency: str
    """Stringa libera per supportare combinazioni (es. 'strategico con scivolamento al
    superficiale su argomenti aridi'). Il valore base resta in ApproachTendency."""

    contextual_variation: str
    confidence: Confidence


class PresentationPreferences(StrictModel):
    for_abstract: str
    for_procedural: str
    for_relational: str
    avoided_formats: list[str] = Field(default_factory=list)
    note: str = "Preferenze contestuali, NON identità sensoriali (no VARK)"
    confidence: Confidence


class Mindset(StrictModel):
    intelligence_belief: str
    """Stringa libera per supportare formulazioni come 'mista (più verso fissa)'.
    Base valori in MindsetBelief."""

    narrative: str
    confidence: Confidence


class PersonalInterests(StrictModel):
    passions: list[str] = Field(default_factory=list)
    expert_in: list[str] = Field(default_factory=list)
    preferred_example_types: list[str] = Field(default_factory=list)
    confidence: Confidence


class GoalOrientationProfile(StrictModel):
    primary: GoalOrientation
    challenge_seeking: str
    failure_response: str
    easy_success_response: str
    confidence: Confidence


class ContextAndConstraints(StrictModel):
    declared_constraints: list[str] = Field(default_factory=list)
    supportive_history: str
    blocking_episodes: str
    formative_experiences: list[str] = Field(default_factory=list)
    confidence: Confidence


class Recommendations(StrictModel):
    start_doing: str
    stop_or_reduce: str
    modify: str
    rationale: str


class InterviewMetadata(StrictModel):
    blocks_completed: int = Field(..., ge=0, le=5)
    spread_across_sessions: bool
    language: str = "it"
    interview_quality: InterviewQuality


class LearningProfile(StrictModel):
    version: str
    generated_at: str
    user_identifier: str
    domain: str

    context: Context
    prior_knowledge: PriorKnowledge
    metacognition: Metacognition
    study_strategies: StudyStrategies
    motivation: Motivation
    cognitive_load: CognitiveLoad
    conscientiousness: Conscientiousness
    approach: Approach
    presentation_preferences: PresentationPreferences
    mindset: Mindset
    personal_interests: PersonalInterests
    goal_orientation: GoalOrientationProfile
    context_and_constraints: ContextAndConstraints
    recommendations: Recommendations
    uncertainty_notes: list[str] = Field(default_factory=list)
    interview_metadata: InterviewMetadata


class LearningProfileEnvelope(StrictModel):
    """Wrapper che corrisponde alla chiave 'learning_profile' nello SKILL.md."""

    learning_profile: LearningProfile
