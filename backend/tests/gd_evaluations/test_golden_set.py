"""Six invented discussions with the band a careful person would give.

Run the paid test after every change of the instructions, the rubric or the limits. It
makes at least 12 calls to the AI and prints a table:

    pytest -m network -s tests/gd_evaluations/test_golden_set.py

The other tests measure the same discussions without AI, so the invented transcripts
are checked on every run.
"""

import asyncio
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from types import SimpleNamespace

import pytest

from src.ai import service as ai_service
from src.gd_evaluations import tasks, utils
from src.gd_evaluations.config import scoring_settings
from src.gd_evaluations.constants import STANDARD_WEIGHTS, Band, Competency, Metric
from tests.gd_evaluations.helpers import Script

TOPIC = "Should remote work be the default for tech companies?"
BRIEF = (
    "Many tech companies let people work from anywhere, and others ask them back to "
    "the office."
)
PLAN = {"rounds": [{"type": "group_discussion", "topic": TOPIC, "brief": BRIEF}]}
WORST_FIRST = [Band.NEEDS_IMPROVEMENT, Band.DEVELOPING, Band.GOOD, Band.STRONG]


class Paced(Script):
    """The words of the AI people are shortened here. `pace` gives them the time that
    they would take, so that the candidate has a realistic share."""

    def __init__(self, pace: float) -> None:
        super().__init__()
        self.pace = pace

    def say(self, who, text, seconds=None, **options):
        if who in "abc":
            seconds = len(text.split()) / 2.6 * self.pace
        line = super().say(who, text, seconds, **options)
        if who == "candidate" and line.interrupted_by is not None:
            self.note("cut_in", f"{line.interrupted_by}:candidate")
        return line


@dataclass(frozen=True)
class Golden:
    name: str
    band: Band
    # Of the speaking time, in percent, without the moderator
    share: int
    write: Callable[[Script], None]
    facts: dict = field(default_factory=dict)


def _open(script: Script) -> None:
    script.say(
        "m",
        "Welcome everyone. Today we discuss whether remote work should be the default "
        "for tech companies. Who would like to begin?",
        phase="gd_opening",
        is_fixed=True,
    )


def _invite(script: Script, question: str) -> None:
    script.note("candidate_invited")
    script.say("m", question)


def strong(script: Script) -> None:
    script.say(
        "candidate",
        "I will start. I suggest we look at three things: hiring, how new people learn, "
        "and cost. On hiring, remote as the default helps, because a company in Pune "
        "can hire a strong engineer from Kochi who cannot move for family reasons.",
    )
    script.say(
        "a",
        "Yes, and people save two hours of travel every day. They are simply happier "
        "at home, so remote should be the rule everywhere.",
    )
    script.say(
        "b",
        "I doubt that. New graduates learn by sitting next to seniors. In a remote team "
        "they wait hours for one answer.",
    )
    script.say(
        "candidate",
        "Arjun makes a fair point about graduates, and I would not ignore it. But the "
        "cause is slow answers, not distance. For example, a team can keep a shared "
        "call open for two hours a day, so a junior asks at once. Nandini, did the "
        "people you know keep such fixed hours?",
    )
    script.say(
        "a", "Some did. The teams without fixed hours struggled much more, I admit."
    )
    script.say(
        "c",
        "What about cost? Offices are expensive, but so is equipment for every home.",
    )
    script.say(
        "candidate",
        "Riya is right that home equipment costs money. Still, a desk in an office is "
        "paid every month, and a laptop and a chair are paid once in some years. So "
        "the saving is real, but I would spend part of it on meeting in person.",
    )
    script.say(
        "b", "Meeting twice a year is not enough to build trust between new people."
    )
    script.say(
        "candidate",
        "Then let us say once a month in the first half year, and less often later. "
        "That answers your worry about trust and keeps the wider hiring. Can we agree "
        "that the default may differ for new people?",
    )
    script.say("b", "Yes, I could accept that for the first six months.")
    _invite(script, "We are near the end. Rahul, could you sum up for us?")
    script.say(
        "candidate",
        "We agreed that remote widens hiring and saves cost. Arjun showed that new "
        "people need quick help, so our answer is remote as the default, with fixed "
        "shared hours and monthly meetings in the first half year. We did not settle "
        "how to pay for equipment.",
        phase="gd_conclusion",
    )


def quiet(script: Script) -> None:
    script.say(
        "a",
        "Remote work must be the default. It saves travel time, it saves rent, and it "
        "lets every company hire from the whole country. I see no reason to go back.",
    )
    script.say(
        "b",
        "There are many reasons. Security is weaker at home, new people learn slowly, "
        "and a team without a shared place loses its culture after a year or two.",
    )
    script.say(
        "c",
        "Both of you speak about feelings. Which of these can a company really measure "
        "before it decides?",
    )
    _invite(script, "Rahul, we have not heard you yet. What do you think?")
    script.say(
        "candidate",
        "Riya asked what can be measured. I would measure how long a new person needs "
        "until the first finished task. If remote teams need twice as long, Arjun is "
        "right about learning. If it is the same, the travel time decides.",
    )
    script.say(
        "a",
        "That is one number, and it says nothing about happiness. People leave when you "
        "force them back, and replacing someone costs months of salary.",
    )
    script.say(
        "b",
        "People also leave when nobody talks to them for weeks, and that happens in "
        "remote companies all the time, as many surveys have shown.",
    )
    script.say(
        "candidate",
        "Both of you describe people who leave, so that is a second number we can "
        "compare. It is better than a guess, because a company can try both ways in "
        "two teams for six months and look at both numbers.",
    )
    script.say(
        "c",
        "A trial sounds good, but the teams know that they are watched, and they work "
        "harder for those months than they would do later.",
    )
    _invite(script, "Rahul, what do you say to that?")
    script.say(
        "candidate",
        "True, so the first month should not count, and the trial needs a full year. "
        "Even then it is not perfect. But a wrong rule for the whole company costs "
        "more than a slow answer.",
    )
    script.say("b", "I can live with a trial that takes a full year.")
    script.say(
        "candidate",
        "Then one more thing. Arjun named security at the start, and we never came back "
        "to it. A trial also shows that: count the incidents in both teams. If we only "
        "count tasks and people who leave, we could choose something that is fast and "
        "not safe.",
    )


def dominant(script: Script) -> None:
    script.say(
        "candidate",
        "Remote work is the only sensible choice and I will explain why. First of all "
        "offices are a waste of money, everybody knows that, and second travel is a "
        "waste of time, everybody knows that too. I worked from home for two years and "
        "my work was excellent, and all my friends say the same thing about their work. "
        "So there is nothing to discuss about this really, companies that force people "
        "back are living in the past and they will lose everyone who is any good, and "
        "then they will understand it, but then it will be too late for them.",
    )
    script.say(
        "b",
        "I see it differently. New people learn slowly without",
        interrupted_by="candidate",
    )
    script.say(
        "candidate",
        "No, no, that is wrong. New people learn from videos and documents, nobody "
        "needs to sit next to anybody. I learned everything alone. Offices are a waste "
        "of money as I said, and travel is a waste of time. If somebody cannot learn "
        "alone then he is in the wrong job, it is as simple as that, and a company "
        "should not pay rent for a whole building only because some people want company "
        "at lunch, because that is not what work is for and never was.",
    )
    script.say(
        "c",
        "Could we look at the cost for people with small flats? They",
        interrupted_by="candidate",
    )
    script.say(
        "candidate",
        "That is not our topic. The topic is remote work and I already said it is "
        "cheaper. My company saved a lot, really a lot. People with small flats can go "
        "to a cafe or to a library, there are enough of them everywhere. The answer is "
        "remote for everyone, always, and I do not understand why we still talk about "
        "it, because offices are a waste of money and travel is a waste of time.",
    )
    script.say("a", "I am for remote work too, but not like this.")
    script.say("m", "Let us hear the others too. Arjun, please go on.")
    script.say(
        "b",
        "Thank you. My point was that help comes late when",
        interrupted_by="candidate",
    )
    script.say(
        "candidate",
        "Help comes late only when people are lazy. In my team everyone answered in "
        "five minutes. So this argument is wrong as well. Remote is better for hiring, "
        "for money, for time, for everything, and that should be our conclusion.",
    )
    script.say("c", "I do not think that we all agree on that conclusion.")
    script.say(
        "candidate",
        "You will agree when you think about it. Nobody gave one good reason against "
        "remote, so it is remote for everyone, always, and we are finished.",
    )


def off_topic(script: Script) -> None:
    script.say("a", "Remote work saves travel time and widens hiring for a company.")
    script.say("b", "But new people learn slowly when nobody sits near them.")
    _invite(script, "Rahul, what is your view on remote work?")
    script.say(
        "candidate",
        "I think cricket is a good example here. Yesterday I watched the match with my "
        "friends and the bowling was so good, the last over was really exciting, and "
        "we all shouted until midnight and then we had some food.",
        id="off1",
    )
    script.note("off_topic_redirect")
    script.say("m", "Let us come back to remote work. Is it good for a company?")
    script.say(
        "candidate",
        "Yes it is good. At home I can watch the matches also. My uncle bought a big "
        "television last month and the picture is very clear, so on weekends the whole "
        "family comes and we enjoy a lot together.",
        id="off2",
    )
    script.note("off_topic_redirect")
    script.say("c", "And what would it mean for the cost of a company?")
    script.say(
        "candidate",
        "Cost is always high now. Petrol is high, tickets for the stadium are high. "
        "Last year I paid double for one ticket and the seat was not even good, you "
        "could not see half of the ground from there.",
        id="off3",
    )
    script.say("b", "I asked how new people should learn. Any ideas on that?")
    script.say(
        "candidate",
        "New people should learn from the seniors like in a cricket team, the captain "
        "tells them. Anyway this season our captain is not in form, I think they will "
        "change him before the next tournament starts.",
        id="off4",
    )
    script.say("m", "Any last words on remote work, Rahul?")
    script.say(
        "candidate",
        "Yes, it is nice. I hope our team wins the next match, it is on Sunday.",
    )


def average(script: Script) -> None:
    script.say("a", "Remote work saves travel time, so it should be the default.")
    script.say(
        "candidate",
        "I agree that remote work is good because people save time. In a big city you "
        "can lose two hours every day in traffic, and that time is better used for "
        "work or for the family.",
    )
    script.say(
        "b", "But new people learn slowly. They need someone who sits near them."
    )
    script.say("c", "And offices cost a lot, do not forget that.")
    script.say(
        "candidate",
        "Yes, offices are expensive. Remote work is also good for the company because "
        "it saves the rent. But some people do not have a good place to work at home, "
        "so that is a problem also.",
    )
    script.say("a", "A company can pay for a desk and a chair at home.")
    script.say("b", "Nobody has answered me on how new people should learn.")
    _invite(script, "Rahul, what would you say to Arjun?")
    script.say(
        "candidate",
        "New people can have online meetings with their seniors. I think that works in "
        "most cases. Maybe they can also come to the office sometimes, so a mix of both "
        "is good for them.",
    )
    script.say("c", "A mix means that you pay for both, the office and the homes.")
    script.say(
        "candidate",
        "That is true, but the office can be smaller then. I think a mix is the best "
        "solution, because everyone gets something, and the company can still save "
        "some money on the rent.",
    )
    script.say("b", "A smaller office could work for us, yes.")
    script.say(
        "candidate",
        "Yes, and people can choose the days. So I would say remote work should be "
        "allowed, but it does not have to be the default for every company.",
    )


def interrupted(script: Script) -> None:
    script.say(
        "candidate",
        "I am for remote as the default, with one condition. The company has to write "
        "down how decisions are made, because at home nobody hears the talk at the",
        interrupted_by="b",
    )
    script.say("b", "Nobody writes things down in real life. This never works.")
    script.say(
        "candidate",
        "Let me finish that thought, Arjun, because it answers you. It does not happen "
        "by itself, I agree. So the team lead writes three lines after each meeting. "
        "That takes five minutes, and people who were not there can still follow.",
    )
    script.say("a", "I like that. It also helps people in other time zones.")
    script.say(
        "candidate",
        "Exactly, Nandini, and it helps new people too, since they can read why "
        "something was decided and do not have to",
        interrupted_by="b",
    )
    script.say("b", "New people do not read. They need a person who shows them.")
    script.say(
        "candidate",
        "They need both. As I was saying, they read why something was decided, and then "
        "they ask a person about it. I would give each new person one senior for the "
        "first three months, with a call every morning. Would that cover your worry?",
    )
    script.say("b", "Partly. A senior with a call every morning does less work.")
    script.say(
        "candidate",
        "That is a real cost, fifteen minutes a day for three months. I think it is "
        "worth it, because without it the same senior repairs mistakes later, and that "
        "takes",
        interrupted_by="c",
    )
    script.say("c", "Do you have any proof for that, or do you just hope so?")
    script.say(
        "candidate",
        "A fair question. I have no study to name, only the two projects that I worked "
        "on. In the one without such calls we rewrote a whole module. So I would test "
        "it with one team first, before it becomes the rule for all.",
    )
    script.say("c", "Good, a test with one team is something I can support.")


GOLDEN = [
    Golden("strong", Band.STRONG, 34, strong, {"summarised": True, "points": 4}),
    Golden("quiet but sharp", Band.GOOD, 18, quiet, {"points": 3}),
    Golden("dominant", Band.DEVELOPING, 72, dominant, {"points": 2, "repeats": 2}),
    Golden("off-topic", Band.NEEDS_IMPROVEMENT, 28, off_topic, {"off_topic": 4}),
    Golden("average", Band.GOOD, 30, average, {"points": 3}),
    Golden("interrupted but composed", Band.STRONG, 33, interrupted, {"points": 3}),
]


def build(golden: Golden) -> utils.Discussion:
    def write(pace: float) -> utils.Discussion:
        script = Paced(pace)
        _open(script)
        golden.write(script)
        return script.build(**golden.facts)

    spoken = write(1)
    others = sum(line.seconds for line in spoken.lines if line.speaker_id in "abc")
    wanted = spoken.speech_seconds * (100 - golden.share) / golden.share
    return write(wanted / others)


def measured(name: str) -> dict[Metric, utils.Measured]:
    golden = next(one for one in GOLDEN if one.name == name)
    return {fact.name: fact for fact in utils.measure(build(golden))}


@pytest.mark.parametrize("golden", GOLDEN, ids=lambda one: one.name)
def test_there_is_enough_to_judge(golden):
    discussion = build(golden)
    _, is_enough = utils.find_limits(discussion, has_finished=True, is_abusive=False)
    assert is_enough, discussion.speech_seconds


def test_the_facts_tell_the_people_apart():
    for golden in GOLDEN:
        value = measured(golden.name)[Metric.SPEAKING_SHARE].value
        assert abs(value - golden.share) < 1
    # It interrupts most of the time, and others are the ones who lose their turn
    dominant = measured("dominant")
    assert dominant[Metric.INTERRUPTIONS_MADE].score <= 2
    assert dominant[Metric.SPEAKING_SHARE].score <= 2
    assert measured("average")[Metric.SPEAKING_SHARE].score == 5
    assert measured("average")[Metric.INTERRUPTIONS_MADE].score == 5
    composed = measured("interrupted but composed")
    assert composed[Metric.INTERRUPTED].value == 3
    assert composed[Metric.POINT_CONTINUED].score == 5
    assert measured("quiet but sharp")[Metric.INVITE_RESPONSE].score == 5


# With the real AI


@pytest.mark.network
async def test_every_discussion_is_near_its_band(rubric, monkeypatch, capsys):
    @asynccontextmanager
    async def no_session():
        async def commit():
            return None

        yield SimpleNamespace(commit=commit)

    async def nothing(*_):
        return None

    # Nothing is saved: neither the passes nor what the calls used
    monkeypatch.setattr(tasks, "async_session_factory", no_session)
    monkeypatch.setattr(tasks.service, "save_pass", nothing)
    monkeypatch.setattr(ai_service, "_save_usage", nothing)

    async def score(golden: Golden):
        discussion = build(golden)
        facts = utils.measure(discussion)
        passes = await tasks.run_passes(
            tasks.Task(
                content=tasks.describe(discussion, facts, rubric, PLAN),
                lines=tasks.number_lines(discussion),
                organisation_id=None,
                model=scoring_settings.model,
            ),
            golden.name,
            [],
        )
        metrics = utils.score_metrics(facts)
        return [
            tasks.join_competency(
                code, passes, metrics.get(code), STANDARD_WEIGHTS[code], {}
            )
            for code in Competency
        ]

    results = await asyncio.gather(*(score(golden) for golden in GOLDEN))
    wrong = []
    with capsys.disabled():
        print(f"\nModel: {scoring_settings.model}")
        for golden, rows in zip(GOLDEN, results, strict=True):
            overall = utils.average((row.score, row.weight) for row in rows)
            band = utils.find_band(overall)
            scores = " ".join(f"{row.competency[:4]} {row.score}" for row in rows)
            print(f"{golden.name:26}{golden.band:18}{band:18}{overall}  {scores}")
            distance = WORST_FIRST.index(band) - WORST_FIRST.index(golden.band)
            if abs(distance) > 1:
                wrong.append(golden.name)
    assert wrong == []
