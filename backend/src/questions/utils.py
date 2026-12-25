from typing import Any

from src.campaigns.constants import CampaignTemplate, SkillNeed, StepKind
from src.questions.constants import (
    MIN_OPTIONS,
    CodeLanguage,
    InterviewerRole,
    QuestionType,
)
from src.questions.schemas import (
    SuggestedCode,
    SuggestedCodeTest,
    SuggestedInterviewQuestion,
    SuggestedQuestions,
    SuggestedRules,
    SuggestedScoreGuide,
    SuggestedSetup,
    SuggestedSkill,
    SuggestedStarter,
    SuggestedStep,
    SuggestedTestQuestion,
    TestQuestionContent,
)

# Checks for one test question, used for people's questions and for the AI's


def find_content_errors(content: TestQuestionContent) -> dict[str, str]:
    """What is wrong with a question of this type: field name to message."""
    errors: dict[str, str] = {}
    if content.type == QuestionType.CHOICE:
        if len(content.options) < MIN_OPTIONS:
            errors["options"] = "Add at least 2 options."
        elif len(set(content.options)) != len(content.options):
            errors["options"] = "Two options are the same."
        if content.correct_option is None:
            errors["correct_option"] = "Choose the correct option."
        elif content.correct_option >= len(content.options):
            errors["correct_option"] = "The correct option is not in the list."
    if content.type == QuestionType.CODE and content.code is None:
        errors["code"] = "Add starter code, sample tests and hidden tests."
    return errors


def content_values(content: TestQuestionContent) -> dict[str, Any]:
    """Column values of a question. Fields of another type are emptied."""
    is_choice = content.type == QuestionType.CHOICE
    code = content.code if content.type == QuestionType.CODE else None
    return {
        "type": content.type,
        "body": content.body,
        "marks": content.marks,
        "options": content.options if is_choice else [],
        "correct_option": content.correct_option if is_choice else None,
        "expected_points": [] if is_choice else content.expected_points,
        "code": code.model_dump(mode="json") if code else {},
    }


# Prepared suggestions for AI_PROVIDER=demo. They go through the same checks as the
# AI's answer, and the campaign is marked as simulated


def _skill(
    name: str, weight: int, reason: str, guide: tuple[str, str, str], *, need: SkillNeed
) -> SuggestedSkill:
    low, middle, high = guide
    return SuggestedSkill(
        name=name,
        need=need,
        weight=weight,
        reason=reason,
        score_guide=SuggestedScoreGuide(low=low, middle=middle, high=high),
    )


def _choice(
    skill: str, body: str, options: list[str], correct: int, marks: int = 5
) -> SuggestedTestQuestion:
    return SuggestedTestQuestion(
        type=QuestionType.CHOICE,
        skill=skill,
        body=body,
        marks=marks,
        options=options,
        correct_option=correct,
        expected_points=[],
        code=None,
    )


def _open(
    skill: str,
    body: str,
    points: list[str],
    *,
    kind: QuestionType = QuestionType.WRITTEN,
    marks: int = 10,
) -> SuggestedTestQuestion:
    return SuggestedTestQuestion(
        type=kind,
        skill=skill,
        body=body,
        marks=marks,
        options=[],
        correct_option=None,
        expected_points=points,
        code=None,
    )


def _ask(
    asked_by: InterviewerRole, skill: str, body: str, follow_up: str, points: list[str]
) -> SuggestedInterviewQuestion:
    return SuggestedInterviewQuestion(
        asked_by=asked_by,
        skill=skill,
        body=body,
        follow_up=follow_up,
        expected_points=points,
    )


def _setup(
    skills: list[SuggestedSkill], *, test: tuple[int, int], interview: tuple[int, int]
) -> SuggestedSetup:
    """Steps are given as (minutes, share). There are no rules: a prepared text cannot
    know what the job description asks for."""
    return SuggestedSetup(
        skills=skills,
        rules=SuggestedRules(
            degrees=[],
            year_from=None,
            year_to=None,
            min_marks=None,
            min_experience=None,
            locations=[],
        ),
        steps=[
            SuggestedStep(
                kind=StepKind.TEST, minutes=test[0], weight=test[1], pass_mark=50
            ),
            SuggestedStep(
                kind=StepKind.INTERVIEW,
                minutes=interview[0],
                weight=interview[1],
                pass_mark=60,
            ),
        ],
    )


HR, DOMAIN, MANAGER = (
    InterviewerRole.HR,
    InterviewerRole.DOMAIN,
    InterviewerRole.MANAGER,
)
REQUIRED, PREFERRED = SkillNeed.REQUIRED, SkillNeed.PREFERRED

COMMUNICATION_GUIDE = (
    "The answer is hard to follow or leaves out the main point",
    "The main point is clear, but some steps or reasons are missing",
    "Explains the point, the reason and an example in a clear order",
)
TEAMWORK_GUIDE = (
    "Speaks only in general terms about working with others",
    "Describes a shared task and their own part in it",
    "Shows how they solved a problem with others and what changed because of it",
)

_CAMPUS = (
    _setup(
        [
            _skill(
                "Programming basics",
                30,
                "Graduates write and read simple code from the first week.",
                (
                    "Names terms but cannot follow a short program",
                    "Follows a short program and explains most of it",
                    "Explains what a program does, where it fails and how to fix it",
                ),
                need=REQUIRED,
            ),
            _skill(
                "Problem solving",
                25,
                "New developers meet problems they have not seen before.",
                (
                    "Guesses without a plan",
                    "Splits the problem into steps, but misses special cases",
                    "Splits the problem, checks special cases and compares solutions",
                ),
                need=REQUIRED,
            ),
            _skill(
                "Databases",
                20,
                "Most applications store and read data.",
                (
                    "Names databases but gives no example",
                    "Writes or explains a simple query with help",
                    "Gives a clear example and explains the choice",
                ),
                need=REQUIRED,
            ),
            _skill(
                "Communication",
                15,
                "Graduates explain their work and ask for help.",
                COMMUNICATION_GUIDE,
                need=PREFERRED,
            ),
            _skill(
                "Teamwork",
                10,
                "Work is shared in small teams.",
                TEAMWORK_GUIDE,
                need=PREFERRED,
            ),
        ],
        test=(20, 40),
        interview=(15, 60),
    ),
    SuggestedQuestions(
        test_questions=[
            _choice(
                "Programming basics",
                "A loop starts with i = 0 and runs while i < 5. After each round, i "
                "grows by 1. How many times does the loop run?",
                ["4", "5", "6", "It never stops"],
                1,
            ),
            _choice(
                "Programming basics",
                "What does a function return in Python when it has no return statement?",
                ["0", "An empty string", "None", "It raises an error"],
                2,
            ),
            _choice(
                "Problem solving",
                "You look for a name in a sorted list of 1,000 names. Which method "
                "needs the fewest comparisons in the worst case?",
                [
                    "Read the list from the start",
                    "Read the list from the end",
                    "Pick names at random",
                    "Compare with the middle and drop one half each time",
                ],
                3,
            ),
            _choice(
                "Databases",
                "Which SQL clause keeps only the groups that match a condition, after "
                "GROUP BY?",
                ["HAVING", "WHERE", "ORDER BY", "LIMIT"],
                0,
            ),
            _open(
                "Databases",
                "A college keeps students and courses. One student can take many "
                "courses, and one course has many students. Which tables would you "
                "create, and how are they connected?",
                [
                    "A table for students and a table for courses",
                    "A third table that connects a student with a course",
                    "Keys that identify each row and link the tables",
                ],
            ),
            _open(
                "Problem solving",
                "A web page that worked yesterday is very slow today. Describe the "
                "first three things you would check, and why.",
                [
                    "Finds out what changed since yesterday",
                    "Checks where the time is spent: network, server or database",
                    "Gives a reason for the order of the checks",
                ],
            ),
            SuggestedTestQuestion(
                type=QuestionType.CODE,
                skill="Programming basics",
                body=(
                    "Read one line with whole numbers separated by spaces. Print the "
                    "sum of the even numbers. Print 0 when there are none."
                ),
                marks=20,
                options=[],
                correct_option=None,
                expected_points=[
                    "Reads all numbers from the line",
                    "Adds only the even numbers, negative ones too",
                    "Prints 0 when there is no even number",
                ],
                code=SuggestedCode(
                    starter=[
                        SuggestedStarter(
                            language=CodeLanguage.PYTHON,
                            code=(
                                "numbers = [int(part) for part in input().split()]\n\n"
                                "# Write your code here\n"
                            ),
                        ),
                        SuggestedStarter(
                            language=CodeLanguage.JAVASCRIPT,
                            code=(
                                'const fs = require("fs");\n'
                                'const line = fs.readFileSync(0, "utf8").trim();\n'
                                "const numbers = line ? "
                                "line.split(/\\s+/).map(Number) : [];\n\n"
                                "// Write your code here\n"
                            ),
                        ),
                    ],
                    sample_tests=[
                        SuggestedCodeTest(input="1 2 3 4", output="6"),
                        SuggestedCodeTest(input="1 3 5", output="0"),
                    ],
                    hidden_tests=[
                        SuggestedCodeTest(input="10", output="10"),
                        SuggestedCodeTest(input="-2 -3 4 8", output="10"),
                        SuggestedCodeTest(input="0 0 7", output="0"),
                        SuggestedCodeTest(input="100 200 301 400", output="700"),
                    ],
                ),
            ),
        ],
        interview_questions=[
            _ask(
                HR,
                "Communication",
                "Tell me about a project you worked on during your studies. What was "
                "it for, and what was your part?",
                "What would you explain differently to someone who is not technical?",
                [
                    "What the project was for",
                    "Their own part in it",
                    "The result or what they learned",
                ],
            ),
            _ask(
                HR,
                "Teamwork",
                "Describe a time when your group did not agree. What did you do?",
                "What happened after that?",
                [
                    "What the disagreement was about",
                    "What they did themselves",
                    "How the group continued",
                ],
            ),
            _ask(
                DOMAIN,
                "Programming basics",
                "Choose a programming language you know. When would you use a list, "
                "and when a dictionary or map?",
                "Can you give one example from your own code?",
                [
                    "A list keeps items in order",
                    "A dictionary finds a value by its key",
                    "A fitting example for each",
                ],
            ),
            _ask(
                DOMAIN,
                "Databases",
                "A query that finds one customer by email is slow because the table "
                "is large. What would you do?",
                "What is the cost of that solution?",
                [
                    "Suggests an index on the email column",
                    "Explains why the index helps",
                    "Knows that an index makes writing slower or needs space",
                ],
            ),
            _ask(
                DOMAIN,
                "Problem solving",
                "How would you find the first letter that appears only once in a word?",
                "How does your solution behave with a very long word?",
                [
                    "Counts the letters first",
                    "Goes through the word again in order",
                    "Handles a word without such a letter",
                ],
            ),
            _ask(
                MANAGER,
                "Problem solving",
                "You have worked on a task for a day and you are stuck. What do you "
                "do next?",
                "What would you say when you ask for help?",
                [
                    "Writes down what was tried",
                    "Asks for help after a fair time",
                    "Asks a clear question",
                ],
            ),
            _ask(
                MANAGER,
                "Teamwork",
                "Two people give you work for the same day, and you can finish only "
                "one. How do you handle it?",
                "Who do you speak to first, and why?",
                [
                    "Tells both people early",
                    "Asks which one is more urgent",
                    "Agrees on a new date for the other",
                ],
            ),
        ],
    ),
)

_LATERAL = (
    _setup(
        [
            _skill(
                "Software development",
                30,
                "The core of the work of an experienced developer.",
                (
                    "Describes features only in general terms",
                    "Explains working solutions, with few reasons",
                    "Explains solutions, their limits and how they are kept simple",
                ),
                need=REQUIRED,
            ),
            _skill(
                "System design",
                25,
                "Experienced developers decide how parts work together.",
                (
                    "Lists technologies without a reason",
                    "Describes a working design, but few risks",
                    "Compares designs and names what happens when a part fails",
                ),
                need=REQUIRED,
            ),
            _skill(
                "Troubleshooting",
                20,
                "Problems in live systems need a careful method.",
                (
                    "Changes things until it works",
                    "Checks logs and finds the likely cause",
                    "Limits the damage, proves the cause and stops it returning",
                ),
                need=REQUIRED,
            ),
            _skill(
                "Code review and quality",
                15,
                "Good reviews keep the code safe to change.",
                (
                    "Looks only at style",
                    "Finds common mistakes and asks for tests",
                    "Finds risks, explains them and suggests a better way",
                ),
                need=PREFERRED,
            ),
            _skill(
                "Communication",
                10,
                "Decisions have to be explained to the team and to others.",
                COMMUNICATION_GUIDE,
                need=PREFERRED,
            ),
        ],
        test=(20, 30),
        interview=(20, 70),
    ),
    SuggestedQuestions(
        test_questions=[
            _choice(
                "Software development",
                "A client may send the same payment request twice after a timeout. "
                "What prevents a second charge?",
                [
                    "A longer timeout on the client",
                    "A unique request key that the server remembers",
                    "A faster server",
                    "Sending the request over HTTPS",
                ],
                1,
            ),
            _choice(
                "System design",
                "A page reads the same data very often, and the data changes once a "
                "day. Which change lowers the load on the database most simply?",
                [
                    "Split the table by month",
                    "Add a second write server",
                    "Cache the result and refresh it when the data changes",
                    "Move the query into the browser",
                ],
                2,
            ),
            _choice(
                "Troubleshooting",
                "Errors started a few minutes after a release and many customers are "
                "affected. What is usually the best first step?",
                [
                    "Roll back the release",
                    "Rewrite the feature",
                    "Wait for more reports",
                    "Add more servers",
                ],
                0,
            ),
            _open(
                "System design",
                "Users upload large files that take two minutes to process. Describe "
                "how you would build this so the page stays usable.",
                [
                    "Processes the file outside the request, for example with a queue",
                    "Shows progress or a status to the user",
                    "Handles a failed or repeated job",
                ],
            ),
            _open(
                "Code review and quality",
                "A teammate asks you to review a change of 1,500 lines that must go "
                "live today. What do you do?",
                [
                    "Looks first at the riskiest parts, such as data and security",
                    "Asks to split the change or to release it behind a switch",
                    "Speaks openly about the risk of a rushed review",
                ],
            ),
            _open(
                "Troubleshooting",
                "An API answers in 200 ms on most days, but takes 5 seconds every "
                "Monday morning. The code has not changed. Explain how you would find "
                "the cause, which data you need, and how you would confirm it.",
                [
                    "Compares Monday's traffic and scheduled jobs with other days",
                    "Measures where the time is spent",
                    "Tests the suspected cause before changing the system",
                    "Plans how to notice the problem earlier next time",
                ],
                kind=QuestionType.CASE,
                marks=20,
            ),
        ],
        interview_questions=[
            _ask(
                HR,
                "Communication",
                "Tell me about a technical decision you had to explain to someone who "
                "is not technical.",
                "How did you know that they understood it?",
                [
                    "What the decision was",
                    "How they adapted the explanation",
                    "What the other person did with it",
                ],
            ),
            _ask(
                HR,
                "Communication",
                "Describe feedback on your work that was difficult to hear. What did "
                "you do with it?",
                "What do you do differently today?",
                [
                    "What the feedback was",
                    "How they checked or used it",
                    "A change that followed",
                ],
            ),
            _ask(
                DOMAIN,
                "Software development",
                "Tell me about a feature you built from start to finish. Which choice "
                "would you make differently now?",
                "What would that change have cost at the time?",
                [
                    "Their own part in the feature",
                    "A real choice with its reasons",
                    "What they learned from it",
                ],
            ),
            _ask(
                DOMAIN,
                "System design",
                "How would you design a service that sends a million notifications a "
                "day?",
                "What happens when the provider is down for an hour?",
                [
                    "Separates accepting a message from sending it",
                    "Prevents sending a message twice",
                    "Retries with a limit and watches failures",
                ],
            ),
            _ask(
                DOMAIN,
                "Troubleshooting",
                "Describe the hardest problem you solved in a live system.",
                "How did you make sure that it would not come back?",
                [
                    "How the damage was limited",
                    "How the cause was proved",
                    "What was changed to prevent it",
                ],
            ),
            _ask(
                MANAGER,
                "Code review and quality",
                "Your team wants to deliver faster, but the number of errors is "
                "growing. What would you suggest?",
                "How would you measure whether it helps?",
                [
                    "Finds out where the errors come from",
                    "Suggests a small, concrete change",
                    "Names a way to measure it",
                ],
            ),
            _ask(
                MANAGER,
                "Software development",
                "You notice halfway that a task will take twice as long as you said. "
                "What do you do?",
                "What do you offer instead?",
                [
                    "Says it early",
                    "Explains the reason",
                    "Offers a smaller first version or a new date",
                ],
            ),
        ],
    ),
)

_SALES = (
    _setup(
        [
            _skill(
                "Understanding customer needs",
                30,
                "A good offer starts with the customer's problem.",
                (
                    "Talks about the product before asking anything",
                    "Asks some questions, but misses the reason behind the need",
                    "Finds the need, its reason and who decides",
                ),
                need=REQUIRED,
            ),
            _skill(
                "Handling objections",
                25,
                "Customers often hesitate because of price or risk.",
                (
                    "Argues or gives a discount at once",
                    "Answers the objection, but does not check the reason",
                    "Finds the reason, answers it and agrees on a next step",
                ),
                need=REQUIRED,
            ),
            _skill(
                "Planning and follow-up",
                20,
                "Regular follow-up keeps opportunities moving.",
                (
                    "Follows up when they remember it",
                    "Keeps a list with dates",
                    "Orders work by value and always agrees on the next step",
                ),
                need=REQUIRED,
            ),
            _skill(
                "Communication",
                25,
                "Customers need clear and honest information.",
                COMMUNICATION_GUIDE,
                need=REQUIRED,
            ),
        ],
        test=(20, 40),
        interview=(15, 60),
    ),
    SuggestedQuestions(
        test_questions=[
            _choice(
                "Understanding customer needs",
                "What is the best first question in a call with a new customer?",
                [
                    "Would you like a discount?",
                    "Can I show you all our features?",
                    "What are you trying to solve at the moment?",
                    "When can you sign?",
                ],
                2,
            ),
            _choice(
                "Handling objections",
                'A customer says: "That is too expensive." What do you do first?',
                [
                    "Ask what they compare the price with",
                    "Offer 20% less",
                    "Repeat the price",
                    "End the call politely",
                ],
                0,
            ),
            _choice(
                "Planning and follow-up",
                "You have time for one call today. Which one do you choose?",
                [
                    "A person who downloaded a brochure a year ago",
                    "A customer who asked for a contract by tomorrow",
                    "A company that has already said no twice",
                    "A friend who may know someone",
                ],
                1,
            ),
            _open(
                "Communication",
                "Write a short email to a customer after a first meeting. They run "
                "three shops and lose time counting stock by hand.",
                [
                    "Repeats the customer's problem in their own words",
                    "Names one clear benefit without exaggerating",
                    "Suggests a next step with a date",
                ],
            ),
            _open(
                "Understanding customer needs",
                "A long-standing customer has ordered 40% less in the last three "
                "months and says that everything is fine. A competitor opened nearby "
                "in the same period. Describe how you prepare for the next visit, "
                "what you ask, and what you could offer.",
                [
                    "Looks at the orders before the visit",
                    "Asks open questions and does not blame the customer",
                    "Finds the reason before making an offer",
                    "Offers something of value other than only a lower price",
                    "Agrees on a next step",
                ],
                kind=QuestionType.CASE,
                marks=20,
            ),
        ],
        interview_questions=[
            _ask(
                HR,
                "Communication",
                "Tell me about a time when you had to give a customer or another "
                "person bad news.",
                "How did the person react, and what did you do then?",
                [
                    "What the news was",
                    "That it was said clearly and early",
                    "What they offered to help",
                ],
            ),
            _ask(
                HR,
                "Planning and follow-up",
                "How do you organise a week with many calls and visits?",
                "What do you drop when a day goes wrong?",
                [
                    "Uses a list or a tool",
                    "Orders tasks by value or date",
                    "Leaves time for follow-up",
                ],
            ),
            _ask(
                DOMAIN,
                "Understanding customer needs",
                "You meet a customer for the first time. How do you find out what "
                "they really need?",
                "Which question has helped you most?",
                [
                    "Prepares before the meeting",
                    "Asks open questions",
                    "Checks that they understood correctly",
                ],
            ),
            _ask(
                DOMAIN,
                "Handling objections",
                "A customer likes your product, but says that this is not the right "
                "time. What do you answer?",
                "When do you stop following up?",
                [
                    "Asks what would make it the right time",
                    "Keeps the pressure low",
                    "Agrees on a date or a clear end",
                ],
            ),
            _ask(
                DOMAIN,
                "Planning and follow-up",
                "Describe a sale, or something else you convinced people of, that "
                "took a long time. How did you keep it moving?",
                "What nearly made it fail?",
                [
                    "The steps they took",
                    "Who had to agree",
                    "How they kept in contact",
                ],
            ),
            _ask(
                MANAGER,
                "Handling objections",
                "A customer asks for a promise that you know we cannot keep. The sale "
                "depends on it. What do you do?",
                "What do you tell your manager?",
                [
                    "Does not make the promise",
                    "Explains what is possible",
                    "Looks for another solution with the team",
                ],
            ),
            _ask(
                MANAGER,
                "Planning and follow-up",
                "You are halfway through the month and far from your target. What do "
                "you change?",
                "How do you decide which customers to call first?",
                [
                    "Looks at the open opportunities",
                    "Chooses the ones with the best chance",
                    "Asks for support early",
                ],
            ),
        ],
    ),
)

_BLANK = (
    _setup(
        [
            _skill(
                "Job knowledge",
                30,
                "The person should know the main tasks of the role.",
                (
                    "Speaks only in general terms about the work",
                    "Describes the main tasks correctly",
                    "Describes the tasks, common mistakes and how to avoid them",
                ),
                need=REQUIRED,
            ),
            _skill(
                "Problem solving",
                25,
                "Every job has situations that are not in the instructions.",
                (
                    "Guesses without a plan",
                    "Finds a workable solution with few reasons",
                    "Compares solutions and explains the choice",
                ),
                need=REQUIRED,
            ),
            _skill(
                "Planning and organisation",
                25,
                "Work has to be finished in the right order and on time.",
                (
                    "Starts with whatever comes first",
                    "Makes a list and follows it",
                    "Orders tasks by importance and adjusts when things change",
                ),
                need=REQUIRED,
            ),
            _skill(
                "Communication",
                20,
                "Information has to reach the right people clearly.",
                COMMUNICATION_GUIDE,
                need=PREFERRED,
            ),
        ],
        test=(20, 40),
        interview=(15, 60),
    ),
    SuggestedQuestions(
        test_questions=[
            _choice(
                "Planning and organisation",
                "Four tasks are due. Which one do you start with?",
                [
                    "A quick one that nobody is waiting for",
                    "The one you like most",
                    "The one that was sent first, whatever it is",
                    "The one that others need before they can continue today",
                ],
                3,
            ),
            _choice(
                "Problem solving",
                "The same mistake has happened three times this month. What helps most?",
                [
                    "Correct it faster each time",
                    "Find out why it happens and change that step",
                    "Ask everyone to be more careful",
                    "Wait to see whether it happens again",
                ],
                1,
            ),
            _choice(
                "Communication",
                "You receive an instruction that can be understood in two ways. What "
                "do you do?",
                [
                    "Ask which meaning is right before you start",
                    "Choose the easier one",
                    "Do both",
                    "Leave it until someone asks",
                ],
                0,
            ),
            _open(
                "Job knowledge",
                "Describe a normal working day in this role. Which task needs the "
                "most care, and why?",
                [
                    "Names real tasks of the role",
                    "Chooses one task and gives a reason",
                    "Says how to avoid a mistake in it",
                ],
            ),
            _open(
                "Planning and organisation",
                "Two colleagues are away today, and three urgent requests arrive "
                "before noon. You can finish two of them. Explain what you do, in "
                "which order, and whom you inform.",
                [
                    "Finds out what each request is needed for",
                    "Chooses an order and gives a reason",
                    "Tells the third person early and offers another time",
                    "Asks for help when it is needed",
                ],
                kind=QuestionType.CASE,
                marks=20,
            ),
        ],
        interview_questions=[
            _ask(
                HR,
                "Communication",
                "Tell me about a piece of work you are proud of. What was your part?",
                "What did others say about it?",
                ["What the work was", "Their own part", "The result"],
            ),
            _ask(
                HR,
                "Communication",
                "Describe a misunderstanding at work or during your studies. How did "
                "you clear it up?",
                "What do you do now to avoid that?",
                [
                    "What was misunderstood",
                    "What they did to clear it up",
                    "What they learned",
                ],
            ),
            _ask(
                DOMAIN,
                "Job knowledge",
                "Which part of this role do you already know well, and how did you "
                "learn it?",
                "Can you give one example?",
                [
                    "A part that belongs to the role",
                    "How they learned it",
                    "A concrete example",
                ],
            ),
            _ask(
                DOMAIN,
                "Job knowledge",
                "What is a common mistake in this kind of work, and how do you "
                "prevent it?",
                "How would you notice it early?",
                ["A realistic mistake", "Its effect", "A way to prevent it"],
            ),
            _ask(
                DOMAIN,
                "Problem solving",
                "Tell me about a problem that you solved without clear instructions.",
                "Which other solution did you consider?",
                [
                    "What the problem was",
                    "The steps they took",
                    "Why they chose this solution",
                ],
            ),
            _ask(
                MANAGER,
                "Planning and organisation",
                "How do you make sure that you finish several tasks on time?",
                "What do you do when a new urgent task arrives?",
                [
                    "Uses a list or a plan",
                    "Orders tasks by importance",
                    "Informs others when a date changes",
                ],
            ),
            _ask(
                MANAGER,
                "Problem solving",
                "You notice a mistake in work that has already been delivered. What "
                "do you do?",
                "Who do you tell first?",
                [
                    "Says it openly and early",
                    "Limits the effect",
                    "Corrects it and prevents it next time",
                ],
            ),
        ],
    ),
)

PREPARED_SUGGESTIONS: dict[
    CampaignTemplate, tuple[SuggestedSetup, SuggestedQuestions]
] = {
    CampaignTemplate.CAMPUS: _CAMPUS,
    CampaignTemplate.LATERAL: _LATERAL,
    CampaignTemplate.SALES: _SALES,
    CampaignTemplate.BLANK: _BLANK,
}
