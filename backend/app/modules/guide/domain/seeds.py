"""The five Nigerian guides seeded into a fresh database, plus the existing FELC template
marked as a non-Nigerian example.

Every format here describes what ScholarsOS generates and what the student's department is
expected to accept - it is our own convention, not a quotation of a regulator's rule. The
student's department is the authority; the guide's job is to make the output structurally
close on the first try, and `department_confirmation_note` says so on every preview.

Chapters 1-3 only: one credit buys one complete Chapter 1-3 project (Pricing §2.1). Chapters
4-5 are listed as `extra_chapter_titles` purely so the preview can explain the whole format,
with no rules and never a credit.
"""

from app.modules.guide.domain.entities import GuideDefinition, GuideRule

__all__ = ["DEPARTMENT_CONFIRMATION_NOTE", "SEEDED_GUIDES"]

DEPARTMENT_CONFIRMATION_NOTE = (
    "This is ScholarOS's default interpretation of a Nigerian department format, not an "
    "official rule from your university. Check it against your department's own guide before "
    "you submit."
)

# --- Chapter 1 rules shared by the APA-style guides -----------------------------------------

_APA_CH1_BACKGROUND = (
    "Start with the issue in its wider context (about 1-2 pages, citing 3-5 studies), then "
    "narrow to the Nigerian setting and finally to the specific institution, firm or group you "
    "are studying. Layer it from broad to narrow; do not state the research problem here, and do "
    "not open with a dictionary definition."
)
_APA_CH1_PROBLEM = (
    "Connect the background directly to the problem: what is not yet known or not yet working, "
    "evidenced from prior studies with specific findings rather than broad claims. State the gap "
    "precisely and why it matters for the Nigerian context. Write at least 2 pages. Do not "
    "describe the research method in this section."
)
_APA_CH1_OBJECTIVES = (
    "Open with one aim sentence that names the variables, then list 3-4 objectives or research "
    "questions, each measurable and each traceable to a variable in the aim. Do not introduce a "
    "new variable here that the aim did not name."
)
_APA_CH1_SIGNIFICANCE = (
    "Give at least one theoretical contribution (how it addresses the gap or informs an existing "
    "framework, with citations) and one practical contribution (who in Nigeria uses this and how, "
    "with citations). Do not list general benefits without linking each to the problem."
)
_APA_CH1_DEFINITIONS = (
    "Define each variable from established sources or textbooks with citations (not a dictionary), "
    "then operationalise it: say exactly how the term is used in this study, with its scope."
)
_APA_CH1_SCOPE = (
    "State the boundaries of the study - the population, the location, the period covered, and "
    "what is deliberately excluded - and justify each boundary briefly. Do not add a limitation "
    "that belongs to the method chapter."
)

_APA_CH2_FRAMEWORK = (
    "Review 2-3 candidate theories or models with citations, then name the one that guides this "
    "study and explain why it fits the variables and the Nigerian setting better than the others."
)
_APA_CH2_CONCEPTS = (
    "Explain the underlying concept of each variable, with citations, before reviewing any study "
    "that measured it - a reader must understand the concept before the evidence makes sense."
)
_APA_CH2_EMPIRICAL = (
    "One study per paragraph: its aim, participants and location, method, and key findings - "
    "summarised, never copied from the abstract. Order studies from foreign contexts to Nigerian "
    "ones, and aim for 4-5 per heading."
)
_APA_CH2_RELATED = (
    "Select at least five studies closely related to the problem, summarise each the same way, and "
    "state the weakness or gap in each. Close by restating this study's aim against the chosen "
    "framework."
)
_APA_CH2_GAP = (
    "State the gap the review established, in one paragraph, and restate this study's aim "
    "against it - no new studies in this section."
)
_APA_CH2_SUMMARY = (
    "Summarise what was reviewed, the key gap the review established, and the framework chosen - "
    "no new studies in the summary."
)

_APA_CH3_DESIGN = (
    "Name the design (quantitative, qualitative or mixed-methods), justify it against the "
    "research problem with at least 2 citations, and connect it to the objectives or questions."
)
_APA_CH3_POPULATION = (
    "Define the population, the sampling technique and why it suits the study, the sample size "
    "with its justification, and the participants' relevant characteristics."
)
_APA_CH3_INSTRUMENT = (
    "Describe the instrument, its items, and how it was developed (adapted, adopted or "
    "self-constructed) with citations for the source instrument. Explain how reliability and "
    "validity will be established - pilot testing or Cronbach's alpha for a questionnaire, expert "
    "validation or source credibility for qualitative work."
)
_APA_CH3_PROCEDURE = (
    "Explain how data will be collected, by whom, where and over what period, including the "
    "ethical approval obtained (your institution's committee, and NHREC where human participants "
    "are involved) and how consent will be recorded."
)
_APA_CH3_ANALYSIS = (
    "Say how each objective will be analysed - name the technique (descriptive statistics, "
    "regression, thematic coding, content analysis), the tool, and why it fits the data type."
)
_APA_CH3_ETHICS = (
    "Cover confidentiality and anonymity, voluntary participation and withdrawal, secure storage, "
    "and the retention period after which the data is destroyed."
)

# --- Chapter 1 rules for an engineering report ---------------------------------------------

_ENG_CH1_BACKGROUND = (
    "Describe the problem the design addresses in its Nigerian engineering context: what fails, "
    "what it costs, and who it affects, citing standards, reports or prior work (1-2 pages). Then "
    "narrow to the specific site, system or component you are working on."
)
_ENG_CH1_PROBLEM = (
    "State the engineering problem precisely: the deficiency, its measurable effect (cost, "
    "downtime, safety, quality), the evidence for it, and why existing solutions do not resolve "
    "it in this context. Do not describe the design in this section."
)
_ENG_CH1_OBJECTIVES = (
    "One aim sentence naming the system to be designed, then 3-4 objectives that are each a "
    "deliverable (design, fabricate, test, evaluate) rather than a wish."
)
_ENG_CH1_SCOPE = (
    "State what the design covers and what it deliberately excludes - capacity, materials, "
    "operating conditions, standards followed - and justify each exclusion with the constraint "
    "that forced it (cost, time, available equipment)."
)
_ENG_CH1_SIGNIFICANCE = (
    "State the practical value to the Nigerian user (cost saved, safety improved, output "
    "increased) and the academic contribution, each with a citation or a measured basis."
)

_ENG_CH2_THEORY = (
    "Review the governing principles and theory behind the design with citations, then the "
    "standards that apply (relevant NIS, BS or IEC standards) and what each requires."
)
_ENG_CH2_EXISTING = (
    "Review existing designs and studies one per paragraph: what was designed, the method, the "
    "measured result, and its limitation for your context. Order from foreign to Nigerian work."
)
_ENG_CH2_GAP = (
    "State the gap the review established - the condition your design must meet that the reviewed "
    "work does not - and restate the aim against it."
)

_ENG_CH3_REQUIREMENTS = (
    "State the design requirements and constraints as a list: capacity, power, materials, cost "
    "ceiling, standards, and the Nigerian operating conditions the design must survive."
)
_ENG_CH3_MATERIALS = (
    "List every material and component with its specification and why it was selected over the "
    "alternatives, with the standard or data sheet it satisfies. Include the bill of materials."
)
_ENG_CH3_METHOD = (
    "Describe the design calculations and the fabrication or construction method step by step, "
    "with the governing equations, assumptions and their sources, so another engineer could "
    "repeat it."
)
_ENG_CH3_TESTING = (
    "Describe the test rig, the measurements, the instruments and their accuracy, the test "
    "matrix, and how results will be compared against the requirements and the standard."
)
_ENG_CH3_SAFETY = (
    "State the hazards of fabrication, testing and operation, the controls applied, and the "
    "standard or regulation each control satisfies."
)

# --- Chapter 1 rules for a sciences (IMRaD) dissertation -----------------------------------

_SCI_CH1_BACKGROUND = (
    "Move from the wider scientific question (1-2 pages, 3-5 citations) to the Nigerian or "
    "local system studied, then to the specific gap. Keep it factual and cited; no method here."
)
_SCI_CH1_PROBLEM = (
    "State the gap in knowledge precisely - what has not been measured, characterised or "
    "explained in this system - with the evidence that establishes the gap."
)
_SCI_CH1_OBJECTIVES = (
    "One aim, then 3-4 specific objectives or hypotheses; each must be testable with the "
    "methods the next chapter describes."
)
_SCI_CH1_SIGNIFICANCE = (
    "State the scientific contribution and the practical contribution for the Nigerian setting, "
    "each cited."
)
_SCI_CH1_SCOPE = (
    "State the samples, sites, organisms, materials or period covered and what is excluded, "
    "with the constraint behind each exclusion."
)

_SCI_CH2_THEORY = (
    "Explain the theory or mechanism at work, with citations, before reviewing any study that "
    "measured it."
)
_SCI_CH2_STUDIES = (
    "One study per paragraph: aim, samples and site, method, key result - summarised, never "
    "copied. Order from foreign to Nigerian studies."
)
_SCI_CH2_GAP = (
    "State the gap, then restate the aim and the objectives the review refined."
)

_SCI_CH3_MATERIALS = (
    "List every reagent, organism, sample or instrument with its source, grade and "
    "specification, so the work can be repeated."
)
_SCI_CH3_METHODS = (
    "Describe each procedure step by step with quantities, conditions and durations, citing the "
    "established protocol it follows or stating that it was adapted."
)
_SCI_CH3_ANALYSIS = (
    "State the statistical or analytical technique for each objective, the tool, the assumptions "
    "checked, and why the technique fits the data."
)
_SCI_CH3_QUALITY = (
    "State the controls, replicates, calibration and blank or negative controls that establish "
    "the result is not an artefact, and the ethics approval for any human or animal sample."
)

# --- Chapter 1 rules for an education faculty project ----------------------------------------

_EDU_CH1_BACKGROUND = (
    "Describe the educational issue from the global picture (1-2 pages, 3-5 citations) to the "
    "Nigerian education system, then to the specific schools, level or subject studied."
)
_EDU_CH1_PROBLEM = (
    "State the problem in terms of teaching and learning: what is not working, for whom, with "
    "evidence from prior studies; state the gap precisely."
)
_EDU_CH1_PURPOSE = (
    "State the purpose in one sentence, then 3-4 research questions or hypotheses tied to the "
    "variables (for example a method, a material, or a learner group)."
)
_EDU_CH1_SIGNIFICANCE = (
    "State the contribution to theory, to Nigerian classroom practice, and to policy or teacher "
    "development, each cited."
)
_EDU_CH1_SCOPE = (
    "State the level, subject, schools or local government areas covered, the period, and what "
    "is excluded, with the reason for each boundary."
)
_EDU_CH1_DEFINITIONS = (
    "Define each variable from established sources with citations, then operationalise it as it "
    "is used in this study."
)

_EDU_CH2_CONCEPTS = (
    "Explain the concept behind each variable with citations before reviewing studies that used "
    "it."
)
_EDU_CH2_THEORY = (
    "Review 2-3 learning theories or models with citations, then name the one guiding this "
    "study and why it fits the Nigerian classroom context."
)
_EDU_CH2_EMPIRICAL = (
    "One study per paragraph: aim, participants and setting, method, findings; order from "
    "foreign to Nigerian studies, 4-5 per heading."
)
_EDU_CH2_SUMMARY = (
    "Summarise the concepts, the studies, the gap and the framework chosen."
)

_EDU_CH3_DESIGN = (
    "Name the design (survey, quasi-experimental, case study, mixed-methods) and justify it "
    "against the research questions with citations."
)
_EDU_CH3_AREA = (
    "Describe the area of the study - the schools, levels, subject and location - and why it "
    "was chosen."
)
_EDU_CH3_POPULATION = (
    "Define the population, the sample and the sampling technique, the sample size and its "
    "justification, and the participants' characteristics."
)
_EDU_CH3_INSTRUMENT = (
    "Describe the instrument, its sections and items, how it was developed with citations, and "
    "how validity (expert review) and reliability (pilot test, Cronbach's alpha) will be "
    "established."
)
_EDU_CH3_PROCEDURE = (
    "Explain how the instrument will be administered, by whom, over what period, with the "
    "approval of the schools and the institution's ethics committee, and how consent is recorded."
)
_EDU_CH3_ANALYSIS = (
    "State the analysis for each research question - mean and standard deviation for "
    "descriptive questions, t-test or ANOVA for group comparisons, thematic coding for "
    "qualitative questions - and why it fits."
)

# --- The five seeded guides ---------------------------------------------------------------


def _rule(key: str, chapter: int, order: int, name: str, instructions: str) -> GuideRule:
    return GuideRule(
        rule_key=key,
        chapter_number=chapter,
        name=name,
        instructions=instructions,
        order=order,
    )


APA7_BUSINESS_SOCIAL_SCIENCES = GuideDefinition(
    slug="apa7_business_social_sciences",
    name="APA 7 - Business and Social Sciences",
    description=(
        "APA 7th edition, chapter 1-3 structure for Nigerian final-year projects in "
        "accounting, banking and finance, business administration, economics, management, "
        "mass communication, sociology, political science and psychology."
    ),
    version=1,
    chapter_titles=(
        (1, "Chapter 1: Introduction"),
        (2, "Chapter 2: Literature Review"),
        (3, "Chapter 3: Research Methodology"),
    ),
    extra_chapter_titles=(
        (4, "Chapter 4: Results and Discussion"),
        (5, "Chapter 5: Conclusion and Recommendations"),
    ),
    rules=(
        _rule("ch1.background", 1, 1, "Ch1: Background of the Study", _APA_CH1_BACKGROUND),
        _rule("ch1.problem", 1, 2, "Ch1: Statement of the Problem", _APA_CH1_PROBLEM),
        _rule("ch1.objectives", 1, 3, "Ch1: Research Objectives and Questions", _APA_CH1_OBJECTIVES),
        _rule("ch1.significance", 1, 4, "Ch1: Significance of the Study", _APA_CH1_SIGNIFICANCE),
        _rule("ch1.scope", 1, 5, "Ch1: Scope of the Study", _APA_CH1_SCOPE),
        _rule("ch1.definitions", 1, 6, "Ch1: Operational Definition of Terms", _APA_CH1_DEFINITIONS),
        _rule("ch2.framework", 2, 1, "Ch2: Theoretical Framework", _APA_CH2_FRAMEWORK),
        _rule("ch2.concepts", 2, 2, "Ch2: Review of Key Concepts", _APA_CH2_CONCEPTS),
        _rule("ch2.empirical", 2, 3, "Ch2: Review of Empirical Studies", _APA_CH2_EMPIRICAL),
        _rule("ch2.related", 2, 4, "Ch2: Review of Related Studies", _APA_CH2_RELATED),
        _rule("ch2.summary", 2, 5, "Ch2: Summary", _APA_CH2_SUMMARY),
        _rule("ch3.design", 3, 1, "Ch3: Research Design", _APA_CH3_DESIGN),
        _rule("ch3.population", 3, 2, "Ch3: Population, Sample and Sampling Technique", _APA_CH3_POPULATION),
        _rule("ch3.instrument", 3, 3, "Ch3: Research Instrument", _APA_CH3_INSTRUMENT),
        _rule("ch3.procedure", 3, 4, "Ch3: Data Collection Procedure", _APA_CH3_PROCEDURE),
        _rule("ch3.analysis", 3, 5, "Ch3: Method of Data Analysis", _APA_CH3_ANALYSIS),
        _rule("ch3.ethics", 3, 6, "Ch3: Ethical Considerations", _APA_CH3_ETHICS),
    ),
)

ENGINEERING_REPORT = GuideDefinition(
    slug="engineering_report",
    name="Engineering Design Report",
    description=(
        "Chapter 1-3 structure for Nigerian engineering design projects (mechanical, civil, "
        "electrical/electronic, chemical, agricultural and mechatronics), with numbered "
        "headings and a design emphasis rather than a survey."
    ),
    version=1,
    chapter_titles=(
        (1, "Chapter 1: Introduction"),
        (2, "Chapter 2: Literature Review"),
        (3, "Chapter 3: Design, Materials and Methods"),
    ),
    extra_chapter_titles=(
        (4, "Chapter 4: Results and Discussion"),
        (5, "Chapter 5: Conclusion, Recommendations and Cost Analysis"),
    ),
    rules=(
        _rule("ch1.background", 1, 1, "Ch1: Background of the Study", _ENG_CH1_BACKGROUND),
        _rule("ch1.problem", 1, 2, "Ch1: Problem Statement", _ENG_CH1_PROBLEM),
        _rule("ch1.objectives", 1, 3, "Ch1: Aim and Objectives", _ENG_CH1_OBJECTIVES),
        _rule("ch1.scope", 1, 4, "Ch1: Scope and Limitations", _ENG_CH1_SCOPE),
        _rule("ch1.significance", 1, 5, "Ch1: Significance of the Study", _ENG_CH1_SIGNIFICANCE),
        _rule("ch2.theory", 2, 1, "Ch2: Theory and Standards", _ENG_CH2_THEORY),
        _rule("ch2.existing", 2, 2, "Ch2: Review of Existing Designs", _ENG_CH2_EXISTING),
        _rule("ch2.gap", 2, 3, "Ch2: Research Gap and Summary", _ENG_CH2_GAP),
        _rule("ch3.requirements", 3, 1, "Ch3: Design Requirements and Constraints", _ENG_CH3_REQUIREMENTS),
        _rule("ch3.materials", 3, 2, "Ch3: Materials and Component Selection", _ENG_CH3_MATERIALS),
        _rule("ch3.method", 3, 3, "Ch3: Design Calculations and Fabrication", _ENG_CH3_METHOD),
        _rule("ch3.testing", 3, 4, "Ch3: Testing and Evaluation", _ENG_CH3_TESTING),
        _rule("ch3.safety", 3, 5, "Ch3: Safety and Standards Compliance", _ENG_CH3_SAFETY),
    ),
)

SCIENCES_IMRAD = GuideDefinition(
    slug="sciences_imrad",
    name="Sciences - IMRaD Dissertation",
    description=(
        "Chapter 1-3 structure for Nigerian science dissertations (microbiology, biochemistry, "
        "chemistry, biology, physics, geology, environmental science), written as a study of a "
        "system rather than a survey of opinion."
    ),
    version=1,
    chapter_titles=(
        (1, "Chapter 1: Introduction"),
        (2, "Chapter 2: Literature Review"),
        (3, "Chapter 3: Materials and Methods"),
    ),
    extra_chapter_titles=(
        (4, "Chapter 4: Results"),
        (5, "Chapter 5: Discussion and Conclusion"),
    ),
    rules=(
        _rule("ch1.background", 1, 1, "Ch1: Background of the Study", _SCI_CH1_BACKGROUND),
        _rule("ch1.problem", 1, 2, "Ch1: Statement of the Problem", _SCI_CH1_PROBLEM),
        _rule("ch1.objectives", 1, 3, "Ch1: Aim, Objectives and Hypotheses", _SCI_CH1_OBJECTIVES),
        _rule("ch1.significance", 1, 4, "Ch1: Significance of the Study", _SCI_CH1_SIGNIFICANCE),
        _rule("ch1.scope", 1, 5, "Ch1: Scope of the Study", _SCI_CH1_SCOPE),
        _rule("ch2.theory", 2, 1, "Ch2: Theoretical Framework", _SCI_CH2_THEORY),
        _rule("ch2.studies", 2, 2, "Ch2: Review of Empirical Studies", _SCI_CH2_STUDIES),
        _rule("ch2.gap", 2, 3, "Ch2: Research Gap and Summary", _SCI_CH2_GAP),
        _rule("ch3.materials", 3, 1, "Ch3: Materials and Reagents", _SCI_CH3_MATERIALS),
        _rule("ch3.methods", 3, 2, "Ch3: Experimental Procedures", _SCI_CH3_METHODS),
        _rule("ch3.analysis", 3, 3, "Ch3: Data Analysis", _SCI_CH3_ANALYSIS),
        _rule("ch3.quality", 3, 4, "Ch3: Quality Control and Ethics", _SCI_CH3_QUALITY),
    ),
)

EDUCATION_FACULTY = GuideDefinition(
    slug="education_faculty",
    name="Education - Faculty of Education Project",
    description=(
        "Chapter 1-3 structure for Nigerian education projects (B.Ed., PGDE, M.Ed.), written "
        "around a teaching and learning problem in schools rather than a firm or an industry."
    ),
    version=1,
    chapter_titles=(
        (1, "Chapter 1: Introduction"),
        (2, "Chapter 2: Review of Related Literature"),
        (3, "Chapter 3: Research Methodology"),
    ),
    extra_chapter_titles=(
        (4, "Chapter 4: Results and Discussion"),
        (5, "Chapter 5: Summary, Conclusion and Recommendations"),
    ),
    rules=(
        _rule("ch1.background", 1, 1, "Ch1: Background to the Problem", _EDU_CH1_BACKGROUND),
        _rule("ch1.problem", 1, 2, "Ch1: Statement of the Problem", _EDU_CH1_PROBLEM),
        _rule("ch1.purpose", 1, 3, "Ch1: Purpose of the Study", _EDU_CH1_PURPOSE),
        _rule("ch1.significance", 1, 4, "Ch1: Significance of the Study", _EDU_CH1_SIGNIFICANCE),
        _rule("ch1.scope", 1, 5, "Ch1: Scope and Delimitations", _EDU_CH1_SCOPE),
        _rule("ch1.definitions", 1, 6, "Ch1: Definition of Terms", _EDU_CH1_DEFINITIONS),
        _rule("ch2.concepts", 2, 1, "Ch2: Review of Key Concepts", _EDU_CH2_CONCEPTS),
        _rule("ch2.theory", 2, 2, "Ch2: Theoretical Framework", _EDU_CH2_THEORY),
        _rule("ch2.empirical", 2, 3, "Ch2: Review of Empirical Studies", _EDU_CH2_EMPIRICAL),
        _rule("ch2.summary", 2, 4, "Ch2: Summary", _EDU_CH2_SUMMARY),
        _rule("ch3.design", 3, 1, "Ch3: Research Design", _EDU_CH3_DESIGN),
        _rule("ch3.area", 3, 2, "Ch3: Area of the Study", _EDU_CH3_AREA),
        _rule("ch3.population", 3, 3, "Ch3: Population and Sample", _EDU_CH3_POPULATION),
        _rule("ch3.instrument", 3, 4, "Ch3: Instrumentation", _EDU_CH3_INSTRUMENT),
        _rule("ch3.procedure", 3, 5, "Ch3: Method of Data Collection", _EDU_CH3_PROCEDURE),
        _rule("ch3.analysis", 3, 6, "Ch3: Method of Data Analysis", _EDU_CH3_ANALYSIS),
    ),
)

GENERIC_APA7 = GuideDefinition(
    slug="generic_apa7",
    name="Generic APA 7",
    description=(
        "The shortest APA 7 structure, for a department whose own guide the student has not yet "
        "checked or whose format this catalogue does not cover. Deliberately minimal so every "
        "chapter is produced and nothing is invented to fill a format we do not know."
    ),
    version=1,
    chapter_titles=(
        (1, "Chapter 1: Introduction"),
        (2, "Chapter 2: Literature Review"),
        (3, "Chapter 3: Methodology"),
    ),
    rules=(
        _rule("ch1.background", 1, 1, "Ch1: Background of the Study", _APA_CH1_BACKGROUND),
        _rule("ch1.problem", 1, 2, "Ch1: Statement of the Problem", _APA_CH1_PROBLEM),
        _rule("ch1.objectives", 1, 3, "Ch1: Research Objectives and Questions", _APA_CH1_OBJECTIVES),
        _rule("ch2.empirical", 2, 1, "Ch2: Review of Empirical Studies", _APA_CH2_EMPIRICAL),
        _rule("ch2.gap", 2, 2, "Ch2: Research Gap and Summary", _APA_CH2_GAP),
        _rule("ch3.design", 3, 1, "Ch3: Research Design", _APA_CH3_DESIGN),
        _rule("ch3.population", 3, 2, "Ch3: Population and Sample", _APA_CH3_POPULATION),
        _rule("ch3.instrument", 3, 3, "Ch3: Research Instrument", _APA_CH3_INSTRUMENT),
        _rule("ch3.analysis", 3, 4, "Ch3: Method of Data Analysis", _APA_CH3_ANALYSIS),
    ),
)

FELC_UNIMAS_FYP1 = GuideDefinition(
    slug="felc-unimas-fyp1",
    name="FELC UNIMAS - FYP1 Writing Guide",
    description=(
        "The FELC FYP1 Writing Guide (prepared by Chuah Kee Man) for a UNIMAS Final Year "
        "Project Dissertation 1. Kept as a non-Nigerian example, clearly marked, so the seeded "
        "catalogue is not all local formats."
    ),
    version=1,
    is_nigerian=False,
    chapter_titles=(
        (1, "Chapter 1: Introduction"),
        (2, "Chapter 2: Literature Review"),
        (3, "Chapter 3: Methodology"),
    ),
    rules=(
        _rule(
            "ch1.background",
            1,
            1,
            "Ch1: Background of the Study",
            "Start by explaining the current issues about the topic from a global/macro "
            "perspective (about 1-2 pages, cite 3-5 suitable studies). Then narrow down to the "
            "chosen context (e.g. a specific country) while still describing the general "
            "background, not the problem itself (about 1-2 pages, cite 3-5 suitable studies). "
            "Introduce the topic without yet addressing the detailed research problem.",
        ),
        _rule(
            "ch1.problem",
            1,
            2,
            "Ch1: Research Problem or Problem Statement",
            "Begin by directly linking the background to the problem being studied. Justify the "
            "importance of addressing this problem using evidence from previous studies, citing "
            "specific details (avoid broad or vague statements). Clearly emphasise the gap in "
            "existing literature or the unresolved issue being explored - explain precisely what "
            "is not well understood. For action research, highlight how the study informs "
            "professional development as a teacher or impacts students. Write at least 2 pages. Do "
            "not mention the research method in this section.",
        ),
        _rule(
            "ch1.hypotheses",
            1,
            3,
            "Ch1: Research Hypotheses (Optional)",
            "Only needed if inferential statistics (a t-test, ANOVA or Pearson correlation) "
            "will address the objectives. Provide each hypothesis in null form (Ho).",
        ),
        _rule(
            "ch1.objectives",
            1,
            4,
            "Ch1: Research Objectives or Research Questions",
            "Start with a general aim in one sentence, then list 3-4 research objectives or "
            "questions linked to the aim and the variables being studied. Make each objective or "
            "question measurable and focused.",
        ),
        _rule(
            "ch1.significance",
            1,
            5,
            "Ch1: Significance of the Study",
            "Explain why the study is important both theoretically and practically (at least one "
            "point each), each linked to the gap, each cited. Avoid general listing of "
            "significance without proper linkage to the study's scope.",
        ),
        _rule(
            "ch1.definitions",
            1,
            6,
            "Ch1: Operational Definition of Terms",
            "Provide definitions of the keywords or variables in the topic, drawn from "
            "established research or books with citations (not a dictionary). Then operationalise "
            "each definition by explaining how the term is used in this study's context.",
        ),
        _rule(
            "ch2.framework",
            2,
            1,
            "Ch2: Theoretical Foundation",
            "Start with a clear theoretical foundation - prefer specific frameworks or models "
            "over broad general theories. Review 2-3 frameworks/models before indicating which "
            "one guides the study. Cite proper papers or books about the frameworks.",
        ),
        _rule(
            "ch2.concepts",
            2,
            2,
            "Ch2: Review of Key Concepts",
            "For each literature review heading, start by reviewing the underlying concepts or "
            "variables first, citing papers that clearly explain the concept. Keep the concepts "
            "related to the study's scope or objectives and keep the review neutral.",
        ),
        _rule(
            "ch2.empirical",
            2,
            3,
            "Ch2: Review of Empirical Studies",
            "Provide evidence from empirical studies - papers with results and a clear mention of "
            "participants and methods. Describe studies one by one (one study per paragraph): "
            "the aim, target participants and location, method used, and key findings. Do not "
            "copy the study abstract. Organise studies from foreign contexts to local ones, about "
            "4-5 per heading.",
        ),
        _rule(
            "ch2.related",
            2,
            4,
            "Ch2: Review of Related Studies",
            "Select at least 5 studies closely related to what is being investigated, to "
            "highlight the research gap further. Summarise each and explain the gap or weakness "
            "in each. At the end, restate the aim of this study and link it to the chosen "
            "theoretical framework.",
        ),
        _rule(
            "ch2.summary",
            2,
            5,
            "Ch2: Summary",
            "Provide a chapter summary of the important details covered in the literature "
            "review - what was reviewed and the most important takeaways (typically the key gaps "
            "identified and the theoretical framework chosen).",
        ),
        _rule(
            "ch3.design",
            3,
            1,
            "Ch3: Research Design",
            "Describe the overall approach (qualitative, quantitative, or mixed-methods) and "
            "justify why this design suits the research problem, citing at least 2 sources.",
        ),
        _rule(
            "ch3.population",
            3,
            2,
            "Ch3: Population and Sample",
            "Define the population being studied, explain the sampling technique and why it "
            "suits the study, and state the sample size with its justification.",
        ),
        _rule(
            "ch3.setting",
            3,
            3,
            "Ch3: Research Setting",
            "Describe where the research will take place and explain why this setting is "
            "relevant or suitable.",
        ),
        _rule(
            "ch3.instrument",
            3,
            4,
            "Ch3: Instrument",
            "Provide details of the instrument, outline the items or questions and explain how "
            "they were developed (adapted, adopted, or self-constructed) with citations. Briefly "
            "explain how reliability and validity will be ensured.",
        ),
        _rule(
            "ch3.procedure",
            3,
            5,
            "Ch3: Data Collection Procedure",
            "Explain how data will be collected (survey, interviews, observation, document "
            "analysis) and justify why these methods are appropriate.",
        ),
        _rule(
            "ch3.analysis",
            3,
            6,
            "Ch3: Data Analysis Methods",
            "Explain how the data will be processed and analysed and justify why the chosen "
            "method fits the data type.",
        ),
        _rule(
            "ch3.ethics",
            3,
            7,
            "Ch3: Ethical Considerations",
            "Indicate how participants' rights will be protected and how collected data will be "
            "handled and destroyed after a stated retention period.",
        ),
    ),
)

SEEDED_GUIDES: tuple[GuideDefinition, ...] = (
    APA7_BUSINESS_SOCIAL_SCIENCES,
    ENGINEERING_REPORT,
    SCIENCES_IMRAD,
    EDUCATION_FACULTY,
    GENERIC_APA7,
    FELC_UNIMAS_FYP1,
)
